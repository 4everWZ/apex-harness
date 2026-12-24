"""Read-only Git observations and checkout-local task state."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from contextlib import contextmanager


def git(root, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", *args], cwd=root, stderr=subprocess.PIPE
    ).decode("utf-8", "surrogateescape")


def root_path():
    output = git(".", "rev-parse", "--show-toplevel")
    return Path(output.rstrip("\r\n"))


def identity(path):
    if path.is_symlink():
        return "link:" + hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    if not path.exists():
        return "missing"
    if not path.is_file():
        raise ValueError(f"Unsupported file or dirty submodule: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(root):
    records = git(root, "status", "--porcelain=v2", "--branch", "-z",
                  "--untracked-files=all", "--no-renames", "--ignore-submodules=none")
    dirty = {}
    for item in records.split("\0"):
        if item.startswith("# branch.oid "):
            head = item.split(" ", 2)[2]
        elif item.startswith("# branch.head "):
            branch = item.split(" ", 2)[2]
        elif item.startswith("? "):
            path = item[2:]
            dirty[path] = ["?", identity(root / path)]
        elif item.startswith("1 "):
            _, xy, sub, _, index_mode, work_mode, _, index, path = item.split(" ", 8)
            if sub.startswith("S") and sub[2:] != "..":
                raise ValueError(f"Review dirty submodule separately: {path}")
            content = git(root / path, "rev-parse", "HEAD").strip() if (
                sub.startswith("S") and (root / path).is_dir()
            ) else identity(root / path)
            dirty[path] = [xy, index_mode, work_mode, index, content]
        elif item and not item.startswith("#"):
            raise ValueError("Unmerged or unsupported Git status. Review manually.")
    return {"head": head, "branch": branch, "dirty": dirty}


def paths(root, *args):
    return set(git(root, *args).split("\0")) - {""}


def changes(root, old, new):
    a, b = old["head"], new["head"]
    pending = {p for p in old["dirty"].keys() | new["dirty"].keys()
               if old["dirty"].get(p) != new["dirty"].get(p)}
    committed, history = set(), set()
    if a != b:
        if "(initial)" in (a, b):
            revision = b if a == "(initial)" else a
            committed = paths(root, "ls-tree", "-r", "--name-only", "-z", revision)
        else:
            committed = paths(root, "diff", "--no-ext-diff", "--no-renames",
                              "--name-only", "-z", a, b, "--")
        if b != "(initial)":
            history = paths(root, "log", "--format=", "--name-only", "--no-renames",
                            "--diff-merges=first-parent", "-z", b if a == "(initial)" else a+".."+b, "--")
    return pending | committed, history


def save(path, state):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(state, stream, separators=(",", ":"))
        os.replace(temporary, path)
    except BaseException:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass  # Preserve the state-write error if cleanup is also denied.
        raise


@contextmanager
def task_file(root, task):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", task):
        raise ValueError("Use a unique lower-case task ID (letters, digits, - or _).")
    folder = Path(git(root, "rev-parse", "--absolute-git-dir").strip()) / "apex-guard"
    folder.mkdir(exist_ok=True)
    path = folder / f"task-{task}.json"
    # Lock a stable sibling, since state updates atomically replace the JSON file.
    with path.with_suffix(".lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield path
