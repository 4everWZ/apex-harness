"""Black-box tests exercise the installed-style directory entry point with real Git."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "tools" / "guard"


class Delivery(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.write("original", "user")
        self.git("add", ".")
        self.commit("initial")

    def write(self, name, body):
        (self.root / name).write_text(body, encoding="utf8")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def commit(self, message):
        self.git("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "-qm", message)

    def guard(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", str(GUARD), *args],
                                cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode, code, (args, result.stdout, result.stderr))
        return json.loads(result.stdout)

    def confirm(self, name="a"):
        ticket = self.guard("review", name)["ticket"]
        self.guard("confirm", name, ticket)
        self.assertEqual(self.guard("verify", name)["status"], "current")
        return ticket

    def test_preexisting_overlap_index_only_and_revert(self):
        self.write("original", "user staged")
        self.git("add", "original")
        self.write("original", "user working")
        self.write("notes", "untouched")
        self.guard("begin", "a")
        self.assertEqual(self.guard("review", "a")["count"], 0)
        self.assertEqual(self.git("show", ":original"), b"user staged")
        self.write("original", "combined")
        review = self.guard("review", "a")
        self.assertEqual(review["preexisting"], ["original"])
        self.guard("confirm", "a", review["ticket"])
        self.git("add", "original")
        self.guard("verify", "a", code=2)
        self.assertEqual(self.git("show", ":original"), b"combined")
        self.assertEqual((self.root / "notes").read_text(), "untouched")
        self.confirm()
        self.write("notes", "different")
        self.guard("discover", "a")
        self.write("notes", "untouched")
        self.guard("verify", "a", code=2)

    def test_multiple_commits_and_late_writers(self):
        self.guard("begin", "a")
        self.write("early", "v1")
        self.git("add", ".")
        self.commit("first")
        self.guard("begin", "a")
        self.git("rm", "-q", "original")
        self.commit("second")
        self.write("new file 中文", "v1")
        report = self.guard("review", "a")
        self.assertEqual(set(report["paths"]), {"early", "original", "new file 中文"})
        self.write("new file 中文", "v2")
        self.guard("confirm", "a", report["ticket"], code=2)
        self.confirm()
        self.git("add", ".")
        self.commit("late")
        self.guard("verify", "a", code=2)
        self.confirm()
        self.write("early", "v2")
        self.guard("verify", "a", code=2)
        self.git("rm", "-qf", "early")
        self.commit("undo early")
        report = self.guard("review", "a")
        self.assertEqual(report["history_only"], ["early"])
        self.assertNotIn("early", report["paths"])

    def test_isolation_and_confirmation(self):
        self.guard("verify", "missing", code=2)
        self.guard("begin", "a")
        self.guard("begin", "b")
        first = self.confirm("a")
        self.guard("review", "b")
        self.guard("confirm", "b", first, code=2)
        self.guard("verify", "b", code=2)
        self.guard("verify", "a")
        self.write("late", "v1")
        self.guard("verify", "a", code=2)
        self.guard("verify", "b", code=2)

    def test_policy_union_recheck_and_missing_tooling(self):
        self.guard("check", code=2)
        self.write(".apex-guard.toml", """
[[rule]]
paths=["*.py"]
skills=["code"]
optional_skills=["docs", "code"]
[[rule]]
paths=["api/*"]
skills=["contract", "code"]
owners=["spec"]
""")
        self.guard("begin", "a")
        found = self.guard("discover", "a", "api/test.py")
        self.assertEqual(found["skills"], ["code", "contract"])
        self.assertEqual(found["optional_skills"], ["docs"])
        self.write("new.py", "pass")
        self.assertEqual(self.guard("discover", "a")["status"], "unchanged")
        self.assertEqual(self.guard("review", "a")["skills"], ["code"])
        self.confirm()
        self.write(".apex-guard.toml", "[[rule]]")
        self.guard("verify", "a", code=3)
        self.write(".apex-guard.toml", "")
        self.guard("verify", "a", code=2)

    def test_case_plan_and_checker_contract(self):
        self.write(".apex-guard.toml", '[documents]\nplans=["plan.md"]\nlinks=["*.md"]')
        self.write("plan.md", "[work](Original)")
        self.guard("begin", "a")
        self.assertIn("plan.md:1", self.guard("check", code=1)["problems"][0])
        self.guard("review", "a", code=1)
        self.write("plan.md", "[work](original)")
        self.write("original", "implemented")
        self.guard("check")
        command = ["--checker", sys.executable, "-B", "adapter.py"]
        self.write("adapter.py", "raise SystemExit(1)")
        self.guard("review", "a", *command, code=1)
        self.guard("review", "a", code=2)
        self.guard("review", "a", "--checker", sys.executable, "-V", code=2)
        code = "import sys,json; assert 'original' in json.load(sys.stdin)['paths']"
        self.write("adapter.py", code)
        report = self.guard("review", "a", *command)
        self.assertEqual(report["inspect"], ["plan.md:1"])
        self.guard("confirm", "a", report["ticket"])
        self.assertTrue(self.guard("verify", "a")["checker"])
        write = "from pathlib import Path; Path('late').touch()"
        self.write("adapter.py", write)
        self.guard("review", "a", *command, code=2)
        self.guard("verify", "a", code=2)

    def test_required_checker_and_truncated_discovery(self):
        self.write(".apex-guard.toml", """
[review]
require_checker=true
[[rule]]
paths=["*"]
skills=["1","2","3","4","5","6","7"]
""")
        self.guard("check", code=2)
        self.guard("begin", "a")
        self.guard("review", "a", code=2)
        first = self.guard("discover", "a", "file")
        self.assertEqual(first["skills_more"], 1)
        self.assertEqual(self.guard("discover", "a", "file")["skills"], ["7"])
        self.assertEqual(self.guard("discover", "a", "file")["status"], "unchanged")
        self.write("added", "one")
        self.guard("discover", "a")
        detail = self.guard("discover", "a", "--detail")
        self.assertEqual(detail["paths"], ["added"])
        self.assertEqual(len(detail["skills"]), 7)

    def test_incremental_discovery_drains_truncated_hints_without_new_paths(self):
        self.write(".apex-guard.toml", """
[[rule]]
paths=["first.py"]
skills=["1","2","3","4","5","6","7"]
optional_skills=["a","b","c","d","e","f","g"]
owners=["own1","own2","own3","own4","own5","own6","own7"]
""")
        self.guard("begin", "a")
        self.write("first.py", "one")
        first = self.guard("discover", "a")
        for kind in ("skills", "optional_skills", "owners"):
            self.assertEqual(first[kind + "_more"], 1)
        second = self.guard("discover", "a")
        self.assertEqual(second["skills"], ["7"])
        self.assertEqual(second["optional_skills"], ["g"])
        self.assertEqual(second["owners"], ["own7"])
        self.assertEqual(self.guard("discover", "a")["status"], "unchanged")

    def test_explicit_discovery_pending_required_supersedes_optional(self):
        self.write(".apex-guard.toml", """
[[rule]]
paths=["first.py"]
optional_skills=["a","b","c","d","e","f","g"]
[[rule]]
paths=["second.py"]
skills=["g"]
""")
        self.guard("begin", "a")
        first = self.guard("discover", "a", "first.py")
        self.assertEqual(first["optional_skills_more"], 1)
        second = self.guard("discover", "a", "second.py")
        self.assertEqual(second["skills"], ["g"])
        self.assertNotIn("optional_skills", second)
        self.assertEqual(self.guard("discover", "a", "first.py")["status"], "unchanged")

    def test_unconfigured_discovery_drains_truncated_paths(self):
        self.guard("begin", "a")
        for i in range(9):
            self.write(f"changed{i}", "change")
        first = self.guard("discover", "a")
        self.assertEqual(first["paths_more"], 3)
        second = self.guard("discover", "a")
        self.assertEqual(first["paths"] + second["paths"], [f"changed{i}" for i in range(9)])
        self.assertEqual(self.guard("discover", "a")["status"], "unchanged")
        self.assertEqual(len(self.guard("discover", "a", "--detail")["paths"]), 9)

    def test_resume_observation_preserves_discovery_and_refreshes_policy(self):
        self.write(".apex-guard.toml", """
[[rule]]
paths=["*.py"]
skills=["old1","old2","old3","old4","old5","old6","old7"]
""")
        self.guard("begin", "a")
        self.write("first.py", "one")
        self.guard("begin", "a")
        first = self.guard("discover", "a")
        self.assertEqual(first["skills_more"], 1)
        self.write(".apex-guard.toml", """
[[rule]]
paths=["*.py"]
skills=["new"]
""")
        self.guard("begin", "a")
        self.assertEqual(self.guard("discover", "a")["skills"], ["new"])
        self.assertEqual(self.guard("discover", "a")["status"], "unchanged")

    def test_same_commit_new_branch_invalidates_confirmation(self):
        self.guard("begin", "a")
        self.confirm()
        original = self.git("rev-parse", "HEAD")
        self.git("switch", "-c", "another-branch")
        self.assertEqual(self.git("rev-parse", "HEAD"), original)
        stale = self.guard("verify", "a", code=2)
        self.assertEqual(stale["status"], "stale")
        self.assertIn("branch", stale["changed"])
        # A deliberate switch can use the original task baseline after re-review.
        self.confirm()

    def test_empty_repo_and_new_domain(self):
        self.root = self.root / "empty"
        self.root.mkdir()
        self.git("init", "-q")
        self.guard("begin", "a")
        self.write("first", "content")
        self.assertEqual(self.guard("discover", "a")["paths"], ["first"])
        self.git("add", ".")
        self.commit("first")
        self.assertEqual(self.guard("review", "a")["paths"], ["first"])


class StateWrite(unittest.TestCase):
    def test_atomic_replace_failure_preserves_state_and_cleans_owned_temp(self):
        spec = importlib.util.spec_from_file_location("apex_guard_workspace", GUARD / "workspace.py")
        workspace = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(workspace)
        with tempfile.TemporaryDirectory(prefix="apex-state-failure-") as directory:
            state = Path(directory) / "state.json"
            state.write_text('{"old": true}', encoding="utf-8")
            with patch.object(workspace.os, "replace", side_effect=PermissionError("fixture")):
                with self.assertRaises(PermissionError):
                    workspace.save(state, {"new": True})
            self.assertEqual(json.loads(state.read_bytes()), {"old": True})
            self.assertEqual(list(state.parent.iterdir()), [state])


if __name__ == "__main__":
    unittest.main()
