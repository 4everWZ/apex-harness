"""Read-only Git observations and checkout-local task state."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from contextlib import contextmanager


def git(root, *args, timeout=None):
    return subprocess.check_output(
        ["git", "-c", "core.fsmonitor=false", "--no-optional-locks", *args],
        cwd=root, stderr=subprocess.PIPE, timeout=timeout
    ).decode("utf-8", "surrogateescape")


def root_path():
    output = git(".", "rev-parse", "--show-toplevel")
    return Path(output.rstrip("\r\n"))


def identity(path, root):
    if path.is_symlink():
        return "link:" + hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("File outside checkout. Review manually.")
    if not path.exists():
        return "missing"
    if not path.is_file():
        raise ValueError(f"Unsupported file or dirty submodule: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def nested_worktrees(root):
    """Only Git-registered siblings with an intact two-way checkout link are independent."""
    common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").rstrip("\r\n"))
    registrations = (common / "worktrees").resolve()
    result = set()
    for record in git(root, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        location = record.partition("\0")[0]
        if not location.startswith("worktree "):
            continue
        child = Path(location.removeprefix("worktree "))
        if child == root or not child.is_relative_to(root) or child.resolve() != child:
            continue
        marker = child / ".git"
        if marker.is_symlink() or not marker.is_file():
            continue
        link = marker.read_bytes().rstrip(b"\r\n")
        if not link.startswith(b"gitdir: "):
            continue
        admin = (child / os.fsdecode(link[8:])).resolve()
        if admin.parent != registrations:
            continue
        # A stale list entry can point to a new, unrelated repository.
        back = os.fsdecode((admin / "gitdir").read_bytes().rstrip(b"\r\n"))
        if (admin / back).resolve() == marker:
            result.add(child)
    return result


def snapshot(root):
    records = git(root, "status", "--porcelain=v2", "--branch", "-z",
                  "--untracked-files=all", "--no-renames", "--ignore-submodules=none")
    dirty = {}
    linked = None
    for item in records.split("\0"):
        if item.startswith("# branch.oid "):
            head = item.split(" ", 2)[2]
        elif item.startswith("# branch.head "):
            branch = item.split(" ", 2)[2]
        elif item.startswith("? "):
            path = item[2:]
            if path.endswith("/"):
                if linked is None:
                    linked = nested_worktrees(root)
                if root / path in linked:
                    continue
                raise ValueError(f"Review unrecognized nested repository separately: {path}")
            dirty[path] = ["?", identity(root / path, root)]
        elif item.startswith("1 "):
            _, xy, sub, _, index_mode, work_mode, _, index, path = item.split(" ", 8)
            if sub.startswith("S") and sub[2:] != "..":
                raise ValueError(f"Review dirty submodule separately: {path}")
            candidate = root / path
            if sub.startswith("S") and candidate.is_dir():
                if not candidate.resolve().is_relative_to(root.resolve()):
                    raise ValueError("Submodule outside checkout. Review manually.")
                content = git(candidate, "rev-parse", "HEAD").strip()
            else:
                content = identity(candidate, root)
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
                            "--diff-merges=first-parent", "--no-ext-diff", "-z",
                            b if a == "(initial)" else a+".."+b, "--")
    return pending | committed, history


def save(path, state, *, indent=None):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(state, stream, separators=(",", ":"), indent=indent)
        os.replace(temporary, path)
    except BaseException:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass  # Preserve the state-write error if cleanup is also denied.
        raise


def cache_folder(git_dir):
    git_dir = Path(git_dir).resolve()
    folder = git_dir / "apex-guard"
    if folder.resolve() != folder:
        raise ValueError("Guard cache must remain inside Git metadata.")
    return folder


@contextmanager
def locked_state(folder, stem):
    folder.mkdir(exist_ok=True)
    path = folder / f"{stem}.json"
    lock_path = path.with_suffix(".lock")
    for candidate in (path, lock_path):
        if candidate.is_symlink() or candidate.resolve().parent != folder.resolve():
            raise ValueError("Guard state must remain inside its cache.")
    # Lock a stable sibling, since state updates atomically replace the JSON file.
    with lock_path.open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield path


@contextmanager
def task_file(root, task):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", task):
        raise ValueError("Use a unique lower-case task ID (letters, digits, - or _).")
    folder = cache_folder(git(root, "rev-parse", "--absolute-git-dir").strip())
    with locked_state(folder, f"task-{task}") as path:
        yield path
