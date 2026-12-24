"""Data-only routing and local references. No project code is loaded from a policy."""

from fnmatch import fnmatchcase
import hashlib
import json
from pathlib import Path
import posixpath
import re
import subprocess
import tomllib
from urllib.parse import unquote

from workspace import paths


def local(root, name):
    path = root / name
    if Path(name).is_absolute() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Expected repository-relative path: {name}")
    return path


def strings(obj, key):
    items = obj.get(key, [])
    if not isinstance(items, list) or not all(isinstance(s, str) and s for s in items):
        raise ValueError(f"Expected an array of strings for {key}")
    return items


def hook_options(cfg):
    options = cfg.get("codex_hook", {})
    if not isinstance(options, dict):
        raise ValueError("Expected a codex_hook table")
    owner = options.get("owner", "apex")
    gate = options.get("gate", "advisory")
    if owner not in ("apex", "project") or gate not in ("advisory", "stop"):
        raise ValueError("Invalid codex_hook owner or gate")
    return owner, gate


def load(root, name):
    path = local(root, name or ".apex-guard.toml")
    if not name and not path.exists():
        return {}, "unconfigured"
    data = path.read_bytes()
    cfg = tomllib.loads(data.decode("utf-8-sig"))
    if cfg.get("version", 1) != 1:
        raise ValueError("Unsupported policy version")
    hook_options(cfg)
    review, documents = cfg.get("review", {}), cfg.get("documents", {})
    if not isinstance(review, dict) or not isinstance(documents, dict):
        raise ValueError("Invalid review or documents table")
    strings(review, "include")
    strings(review, "owners")
    if "skill" in review and not isinstance(review["skill"], str):
        raise ValueError("Expected a skill name")
    if not isinstance(review.get("require_checker", False), bool):
        raise ValueError("Expected a boolean for require_checker")
    for key in ("plans", "links"):
        for item in strings(documents, key):
            local(root, item)
    if not isinstance(cfg.get("rule", []), list):
        raise ValueError("Expected [[rule]] entries")
    for rule in cfg.get("rule", []):
        if not isinstance(rule, dict) or not strings(rule, "paths"):
            raise ValueError("Missing rule paths")
        for key in ("skills", "optional_skills", "owners"):
            strings(rule, key)
    return cfg, hashlib.sha256(data).hexdigest()


def matches(name, patterns):
    return any(fnmatchcase(name, pattern) for pattern in patterns)


def candidates(cfg, names):
    review = cfg.get("review", {})
    selected = sorted(n for n in names if matches(n, review.get("include", ["*"])))
    result = {"skills": set(), "optional_skills": set(), "owners": set()}
    if selected:
        if review.get("skill"):
            result["skills"].add(review["skill"])
        result["owners"].update(review.get("owners", []))
        for rule in cfg.get("rule", []):
            if any(matches(n, rule["paths"]) for n in selected):
                for key in result:
                    result[key].update(rule.get(key, []))
    result["optional_skills"] -= result["skills"]
    return {k: sorted(v) for k, v in result.items()}


def references(root, cfg, changed):
    """Check configured inline local links against Git spelling, flag plan evidence locations."""
    docs = cfg.get("documents", {})
    plans, globs = set(docs.get("plans", [])), docs.get("links", [])
    if not plans and not globs:
        return [], []
    files = {n for n in paths(root, "ls-files", "-co", "--exclude-standard", "-z")
             if (root / n).is_file() and not (root / n).is_symlink()}
    known = files | {p.as_posix() for n in files for p in Path(n).parents}
    problems = [f"Missing plan: {n}" for n in sorted(plans - files)]
    inspect = set()
    for name in sorted(n for n in files if n in plans or matches(n, globs)):
        text = local(root, name).read_text("utf-8-sig")
        fence = None
        for number, line in enumerate(text.splitlines(), 1):
            marker = line.lstrip()[:3]
            if marker in ("~~~", "```"):
                if fence is None or marker == fence:
                    fence = None if fence else marker
                continue
            if fence:
                continue
            for match in re.finditer(r"\]\((<[^>]+>|[^\s)]+)(?:\s+['\"][^)]*['\"])?\)", line):
                target = re.split("[?#]", match[1].strip("<>"), 1)[0]
                if not target or re.match(r"^(?:[a-zA-Z][\w+.-]*:|/)", target):
                    continue
                dest = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(target)))
                if dest not in known:
                    problems.append(f"{name}:{number} missing or wrong case: {dest}")
                if name in plans and dest in changed:
                    inspect.add(f"{name}:{number}")
    return problems, sorted(inspect)


def run_checks(root, cfg, changed, command):
    problems, inspect = references(root, cfg, changed)
    if command:
        # Only an explicitly provided argv runs. Policy text never becomes a command.
        payload = json.dumps({"version": 1, "paths": sorted(changed)})
        completed = subprocess.run(command, cwd=root, input=payload.encode(), capture_output=True)
        if completed.returncode:
            log = (completed.stderr or completed.stdout).decode("utf-8", "replace")
            problems.extend(log.splitlines() or [f"Checker failed ({completed.returncode})"])
    return problems, inspect
