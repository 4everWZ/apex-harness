"""APEX delivery guard. Run this directory with Python 3.11+ from the target checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import sys

from policy import candidates, load, run_checks
from workspace import changes, paths, root_path, save, snapshot, task_file


def emit(status, code=0, **data):
    result = {"status": status}
    for key, value in data.items():
        if not value and value != 0:
            continue
        if isinstance(value, list) and not ARGS.detail and len(value) > 6:
            result[key + "_more"] = len(value) - 6
            value = value[:6]
        result[key] = value
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    return code


def observe(root, policy):
    cfg, stamp = load(root, policy)
    current = snapshot(root)
    current["policy"] = stamp
    current["engine"] = ENGINE
    return cfg, current


def checker_id(command):
    return hashlib.sha256(json.dumps(command).encode()).hexdigest()


def execute(root, args, path):
    if path.exists():
        task = json.loads(path.read_bytes())
        if task.get("schema") != 1 or task.get("root") != str(root):
            raise ValueError("Incompatible task state. Use a fresh task ID.")
        if args.action == "begin" and args.policy and args.policy != task.get("policy"):
            raise ValueError("Task already has a different policy.")
    elif args.action != "begin":
        return emit("missing", 2)
    else:
        _, start = observe(root, args.policy)
        task = {"schema": 1, "root": str(root), "policy": args.policy,
                "start": start, "last": start, "hints": {}}
        save(path, task)
        return emit("started", head=start["head"][:12], existing=len(start["dirty"]),
                    policy="default" if start["policy"] == "unconfigured" else "configured")

    policy = task["policy"]
    try:
        cfg, current = observe(root, policy)
    except (OSError, ValueError, subprocess.CalledProcessError):
        if task.pop("review", None):
            save(path, task)
        raise
    previous = task["last"]
    if previous != current:
        if task.pop("review", None):
            task["stale"] = [key for key in current if previous.get(key) != current[key]]
        # Keep the discovery cursor until its paths have actually been routed.
        task.setdefault("discovery", previous)
        task["last"] = current
        save(path, task)
    if args.action == "begin":
        return emit("resumed", head=task["start"]["head"][:12])
    if args.action == "discover":
        # A detail request may follow a truncated incremental response.
        cursor = task.pop("discovery", previous)
        source = task["start"] if args.detail else cursor
        delta, history = changes(root, source, current)
        names = delta | history | {n.replace("\\", "/").removeprefix("./") for n in args.paths}
        pending = task.pop("pending", {})
        if current["policy"] != cursor["policy"]:
            task["hints"] = {}
            pending = {}
            net, committed = changes(root, task["start"], current)
            names.update(net | committed)
            delta.update(net)
            history.update(committed)
        found = candidates(cfg, names)
        unseen = {kind: set(values) | set(pending.get(kind, []))
                  for kind, values in found.items()}
        # Required guidance supersedes optional hints even across discoveries.
        unseen["optional_skills"] -= (unseen["skills"] | set(task["hints"].get("skills", [])))
        new = {}
        for kind, values in unseen.items():
            seen = set(task["hints"].get(kind, []))
            new[kind] = sorted(values if args.detail else values - seen)
            delivered = new[kind] if args.detail else new[kind][:6]
            task["hints"][kind] = sorted(seen | set(delivered))
        path_hints = set(pending.get("paths", []))
        if not any(found.values()) and (delta or history):
            path_hints.update(delta | history)
        new["paths"] = sorted(names | path_hints if args.detail else path_hints)
        if not args.detail:
            # Persist only what the compact response has not yet shown.
            tail = {kind: values[6:] for kind, values in new.items() if len(values) > 6}
            if tail:
                task["pending"] = tail
        save(path, task)
        if args.detail:
            return emit("discovery", **new)
        return emit("new" if any(new.values()) else "unchanged", **new)
    if args.action == "review":
        task.pop("review", None)
        task.pop("stale", None)
        save(path, task)
        net, history = changes(root, task["start"], current)
        names = net | history
        if args.checker:
            selected = checker_id(args.checker)
            if task.get("checker_id", selected) != selected:
                return emit("checker-mismatch", 2)
            task["checker_id"] = selected
            save(path, task)
        elif task.get("checker_id") or cfg.get("review", {}).get("require_checker"):
            return emit("checker-required", 2)
        problems, inspect = run_checks(root, cfg, names, args.checker)
        if current != observe(root, policy)[1]:
            return emit("changed-during-review", 2)
        info = dict(paths=sorted(net), history_only=sorted(history - net),
                    preexisting=sorted(names & task["start"]["dirty"].keys()),
                    inspect=inspect, **candidates(cfg, names))
        if problems:
            return emit("failed", 1, problems=problems, **info)
        ticket = secrets.token_hex(10)
        task["review"] = {"id": ticket, "confirmed": False, "checker": bool(args.checker)}
        save(path, task)
        return emit("review", ticket=ticket, base=task["start"]["head"][:12],
                    head=current["head"][:12], count=len(names), checker=bool(args.checker), **info)

    if args.action == "verify" and args.if_changed:
        start = task["start"]
        if all(start.get(key) == current[key] for key in ("head", "branch", "dirty", "policy", "engine")):
            return emit("unchanged")
    record = task.get("review")
    if not record:
        return emit("stale" if task.get("stale") else "unreviewed", 2, changed=task.get("stale"))
    if args.action == "confirm":
        if record["id"] != args.ticket:
            return emit("wrong-ticket", 2)
        record["confirmed"] = True
        save(path, task)
        return emit("confirmed")
    if not record["confirmed"]:
        return emit("unconfirmed", 2)
    return emit("current", checker=record["checker"])


def main(args):
    if args.action == "hook":
        from codex_hook import run_hook
        return run_hook()
    if args.action == "install-hook":
        from codex_hook import install
        return install(args.codex_home)
    root = root_path()
    if args.action == "check":
        cfg, _ = load(root, args.policy)
        if cfg.get("review", {}).get("require_checker") and not args.checker:
            return emit("checker-required", 2)
        names = paths(root, "ls-files", "-co", "--exclude-standard", "-z")
        if not args.checker and not any(cfg.get("documents", {}).get(k) for k in ("links", "plans")):
            return emit("unconfigured", 2)
        problems, _ = run_checks(root, cfg, names, args.checker)
        return emit("failed" if problems else "checked", int(bool(problems)), problems=problems)
    with task_file(root, args.task) as path:
        return execute(root, args, path)


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    actions.add_parser("hook", help="Codex lifecycle adapter (JSON on stdin)")
    install = actions.add_parser("install-hook", help="register the optional user hook")
    install.add_argument("--codex-home", type=Path, help="explicit Codex home (default CODEX_HOME or ~/.codex)")
    for name in ("begin", "discover", "review", "confirm", "verify", "check"):
        sub = actions.add_parser(name)
        if name != "check":
            sub.add_argument("task")
        if name in ("begin", "check"):
            sub.add_argument("--policy", help="root-relative TOML file")
        if name == "discover":
            sub.add_argument("paths", nargs="*")
        if name == "confirm":
            sub.add_argument("ticket")
        if name == "verify":
            sub.add_argument("--if-changed", action="store_true",
                             help="report unchanged when the observed task scope is unchanged")
        if name in ("discover", "review", "check"):
            sub.add_argument("--detail", action="store_true")
        if name in ("review", "check"):
            sub.add_argument("--checker", nargs=argparse.REMAINDER, help="trusted command and args, last")
    return cli


if __name__ == "__main__":
    ENGINE = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(Path(__file__).parent.glob("*.py")))).hexdigest()
    ARGS = parser().parse_args()
    ARGS.detail = getattr(ARGS, "detail", False)
    try:
        if getattr(ARGS, "checker", None) == []:
            raise ValueError("Missing checker command")
        sys.exit(main(ARGS))
    except subprocess.CalledProcessError as exc:
        sys.exit(emit("unavailable", 3, reason=exc.stderr.decode("utf-8", "replace")[:256]))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(emit("unavailable", 3, reason=str(exc)[:256]))
