"""Black-box tests exercise the installed-style directory entry point with real Git."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main()
