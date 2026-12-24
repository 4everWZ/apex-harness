"""Thin, optional Codex lifecycle adapter. Never execute a project hook or checker."""

import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tomllib

from policy import hook_options
from workspace import cache_folder, git, locked_state, save

EVENTS = ("UserPromptSubmit", "Stop")
TIMEOUT = 4
GUARD = Path(__file__).resolve().parent
UNAVAILABLE = "APEX could not observe the task. Use the repository's manual review if delivery changes."


def digest(*values):
    return hashlib.sha256("\0".join(values).encode("utf-8")).hexdigest()[:40]


def bounded_config(path, root, parse):
    if not path.exists():
        return {}
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Configuration outside checkout")
    with path.open("rb") as stream:
        data = stream.read(128 * 1024 + 1)
    if len(data) > 128 * 1024:
        raise ValueError("Configuration too large")
    result = parse(data.decode("utf-8-sig"))
    if not isinstance(result, dict):
        raise ValueError("Expected configuration object")
    return result


def known_delivery(group, event):
    signatures = set()
    for entry in group.get(event, []):
        for handler in entry.get("hooks", []):
            if handler.get("type") != "command":
                continue
            command = handler.get("command", "")
            if os.name == "nt":
                command = handler.get("commandWindows", handler.get("command_windows", command))
            if not isinstance(command, str):
                continue
            # Compatible, explicitly identified project doc_guard protocol (both events).
            if (re.search(r"\bpython(?:3|\.exe)?\s+-m\s+tools\.ci\.doc_guard\s+hook\b", command)
                    or ("runpy.run_module('tools.ci.doc_guard'" in command
                        and "sys.argv=['doc_guard','hook']" in command)):
                signatures.add(command)
    return signatures


def project_delivery(root, cwd, common_dir):
    owner, gate = hook_options(bounded_config(root / ".apex-guard.toml", root, tomllib.loads))
    if owner == "project":
        return True, gate
    # Check the existing compatible project protocol only when its implementation exists.
    # The declaration selects a workflow; it never proves Codex trusted or ran it.
    roots = [root]
    if common_dir.name == ".git" and common_dir.parent != root:
        roots.append(common_dir.parent)
    for base in roots:
        if not all((base / name).is_file() and (base / name).resolve().is_relative_to(base.resolve())
                   for name in ("tools/ci/doc_guard/hooks.py", "tools/ci/doc_guard/__main__.py")):
            continue
        relative = cwd.relative_to(root)
        layers = [base] + [base.joinpath(*relative.parts[:i]) for i in range(1, len(relative.parts) + 1)]
        start, stop = set(), set()
        for layer in layers:
            for path, parse in ((layer / ".codex/hooks.json", json.loads),
                                (layer / ".codex/config.toml", tomllib.loads)):
                group = bounded_config(path, base, parse).get("hooks", {})
                start.update(known_delivery(group, "UserPromptSubmit"))
                stop.update(known_delivery(group, "Stop"))
        if start & stop:
            return True, gate
    return False, gate


def guard(root, *args):
    completed = subprocess.run([sys.executable, "-I", "-B", str(GUARD), *args],
                               cwd=root, capture_output=True, timeout=TIMEOUT)
    result = json.loads(completed.stdout)
    return result["status"]


def context(task, *, resumed=False):
    if resumed:
        text = f"APEX baseline {task} is still active. Reuse it at the next delivery milestone."
    else:
        text = (f"APEX baseline {task}. For substantive delivery, reuse it with apex-guard review/confirm/verify; "
                "inspect actual behavior and existing spec, plan and acceptance owners using managing-project-docs "
                "if available. Do not start a second baseline; read-only work needs no review.")
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}


def reason(task):
    return (f"APEX delivery review pending for {task}. At the delivery milestone inspect the actual diff, "
            "related maintained documents and evidence, then use apex-guard review, confirm and verify "
            "with this task ID. If coverage is unavailable, state the gap.")


def task_state(folder, task):
    if not re.fullmatch(r"hook-[0-9a-f]{40}", task):
        raise ValueError("Invalid hook task")
    path = folder / f"task-{task}.json"
    if path.is_symlink() or path.resolve().parent != folder.resolve():
        raise ValueError("Invalid task path")
    return json.loads(path.read_bytes()) if path.exists() else None


def handle(payload):
    event = payload.get("hook_event_name")
    session, turn, cwd = (payload.get(k) for k in ("session_id", "turn_id", "cwd"))
    if event not in EVENTS or payload.get("agent_id") or not all(
        isinstance(s, str) and s and len(s) <= 4096 for s in (session, turn, cwd)
    ):
        return {}
    cwd = Path(cwd).resolve()
    if cwd != Path.cwd().resolve():
        return {}  # The hook must run in the session checkout, not a payload-selected target.
    try:
        root, git_dir, common_dir = (Path(p).resolve() for p in git(
            cwd, "rev-parse", "--path-format=absolute", "--show-toplevel",
            "--absolute-git-dir", "--git-common-dir", timeout=1.5
        ).splitlines())
    except subprocess.CalledProcessError:
        return {}  # Non-Git is not a delivery gate.
    if not cwd.is_relative_to(root):
        return {}
    delegated, gate = project_delivery(root, cwd, common_dir)
    if delegated:
        return {}
    folder = cache_folder(git_dir)
    key, turn_key = digest(session), digest(turn)
    # No prompt, tool IO, assistant text or raw session/turn IDs enter this state.
    with locked_state(folder, f"hook-{key}") as path:
        state = json.loads(path.read_bytes()) if path.exists() else {}
        task = state.get("task")
        if event == "UserPromptSubmit":
            if state.get("turn") == turn_key or state.get("previous") == turn_key:
                return {}  # Same-turn steering or a late duplicate.
            previous = state.get("turn")
            if task:
                if task_state(folder, task) is None:
                    # A missing baseline cannot be recreated halfway through this turn.
                    save(path, {"turn": turn_key, "previous": previous})
                    return {"systemMessage": UNAVAILABLE}
                state.update(turn=turn_key, previous=previous)
                save(path, state)
                return {} if state.get("clean") else context(task, resumed=True)
            task = "hook-" + digest(session, turn)
            result = guard(root, "begin", task)
            if result not in ("started", "resumed"):
                return {"systemMessage": UNAVAILABLE}
            save(path, {"task": task, "turn": turn_key, "previous": previous})
            return context(task)

        if not task or state.get("turn") != turn_key:
            return {}  # A Stop from another turn/subagent cannot close the active task.
        record = task_state(folder, task)
        if record is None:
            save(path, {"turn": turn_key, "previous": state.get("previous")})
            return {"systemMessage": UNAVAILABLE}
        confirmed = bool(record.get("review", {}).get("confirmed"))
        if state.get("notified") and not confirmed:
            return {}  # One advisory per unfinished milestone; no re-scan on each turn.
        status = guard(root, "verify", task, "--if-changed")
        if status == "unchanged" and not confirmed:
            # Reuse one read-only baseline across turns rather than accumulating task files.
            # This also leaves it available if a late writer changes the checkout.
            state["clean"] = True
            save(path, state)
            return {}
        if status in ("unchanged", "current"):
            # Keep the confirmed receipt. The next prompt establishes a new milestone.
            save(path, {"turn": turn_key, "previous": state.get("previous")})
            return {}
        state.pop("clean", None)
        state["notified"] = True
        save(path, state)
        if status not in ("unreviewed", "unconfirmed", "stale"):
            return {"systemMessage": UNAVAILABLE}
        if gate == "stop" and not state.get("blocked") and not payload.get("stop_hook_active"):
            state["blocked"] = True
            save(path, state)
            return {"decision": "block", "reason": reason(task)}
        return {"systemMessage": reason(task)}


def run_hook():
    try:
        result = handle(json.load(sys.stdin.buffer))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        result = {"systemMessage": UNAVAILABLE}
    print(json.dumps(result, ensure_ascii=True))
    return 0


def hook_group():
    argv = [sys.executable, "-I", "-B", str(GUARD), "hook"]
    handler = {"type": "command", "command": shlex.join(argv), "timeout": 8}
    if os.name == "nt":
        # Codex Windows session shell is PowerShell; use the native call operator.
        handler["commandWindows"] = "& " + " ".join("'" + s.replace("'", "''") + "'" for s in argv)
    return {"hooks": [handler]}


def install(home):
    home = (home or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")).resolve()
    home.mkdir(parents=True, exist_ok=True)
    inline = bounded_config(home / "config.toml", home, tomllib.loads).get("hooks", {})
    if any(value for name, value in inline.items() if name != "state"):
        raise ValueError("Existing inline hooks: merge the two APEX events there instead of duplicating sources.")
    path = home / "hooks.json"
    if path.is_symlink():
        raise ValueError("Existing hooks.json is a link; review the registration target manually.")
    original = path.read_bytes() if path.exists() and path.stat().st_size <= 128 * 1024 else None
    data = bounded_config(path, home, json.loads)
    hooks = data.setdefault("hooks", {})
    group = hook_group()
    changed = False
    for event in EVENTS:
        groups = hooks.setdefault(event, [])
        if group in groups:
            continue
        for old in groups:
            for handler in old.get("hooks", []):
                commands = (handler.get("command"), handler.get("commandWindows"), handler.get("command_windows"))
                if any(isinstance(cmd, str) and str(GUARD) in cmd and "hook" in cmd
                       for cmd in commands):
                    raise ValueError("Existing APEX handler differs; review its registration before replacement.")
        groups.append(group)
        changed = True
    if changed:
        if (path.read_bytes() if path.exists() else None) != original:
            raise ValueError("hooks.json changed during installation. Re-read before updating.")
        save(path, data, indent=2)
    print(json.dumps({"status": "installed" if changed else "already-installed",
                      "events": list(EVENTS), "trust": "Review and trust via Codex /hooks"}))
    return 0
