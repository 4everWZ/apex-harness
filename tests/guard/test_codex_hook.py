"""Isolated Git fixtures using the documented Codex hook JSON event shape."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

GUARD = Path(__file__).resolve().parents[2] / "tools" / "guard"
SECRET = "never-copy-this-prompt-or-tool-output"


class Hook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="apex-hook-test-")
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)
        self.root = self.repo("main")

    def repo(self, name):
        root = self.temp / name
        root.mkdir()
        self.git(root, "init", "-q")
        (root / "original").write_text("initial")
        self.git(root, "add", ".")
        self.commit(root)
        return root

    def git(self, root, *args):
        return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE)

    def commit(self, root):
        self.git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "-qm", "fixture")

    def write(self, name, text):
        dest = self.root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")

    def payload(self, event, turn="one", session="session", root=None, **fields):
        return {"session_id": session, "turn_id": turn, "cwd": str(root or self.root),
                "hook_event_name": event, "model": "fixture", "permission_mode": "default",
                "transcript_path": SECRET, "prompt": SECRET, "last_assistant_message": SECRET,
                **fields}

    def cli(self, *args, root=None, payload=None, code=0, env=None):
        result = subprocess.run([sys.executable, "-I", "-B", str(GUARD), *args],
                                cwd=root or self.root, input=json.dumps(payload).encode() if payload else None,
                                capture_output=True, timeout=15, env=env)
        self.assertEqual(result.returncode, code, (args, result.stdout, result.stderr))
        self.assertNotIn(SECRET.encode(), result.stdout + result.stderr)
        return json.loads(result.stdout)

    def hook(self, event, turn="one", session="session", root=None, **fields):
        payload = self.payload(event, turn, session, root, **fields)
        return self.cli("hook", root=root, payload=payload)

    def start(self, **fields):
        text = self.hook("UserPromptSubmit", **fields)["hookSpecificOutput"]["additionalContext"]
        return re.search(r"hook-[0-9a-f]{40}", text)[0]

    def cache(self, root=None):
        git_dir = Path(self.git(root or self.root, "rev-parse", "--absolute-git-dir").decode().strip())
        return git_dir / "apex-guard"

    def confirm(self, task, root=None):
        review = self.cli("review", task, root=root)
        self.cli("confirm", task, review["ticket"], root=root)
        return review

    def test_read_only_steering_and_no_tool_io_retention(self):
        self.write("original", "preexisting edit")
        task = self.start()
        self.assertEqual(self.hook("UserPromptSubmit"), {})
        self.assertEqual(self.hook("PostToolUse", tool_name="Bash", tool_response=SECRET), {})
        self.assertEqual(self.hook("SubagentStop", agent_id="worker"), {})
        self.assertEqual(self.hook("Stop"), {})
        self.assertEqual(self.hook("UserPromptSubmit", turn="two"), {})
        self.assertEqual(self.hook("Stop", turn="two"), {})
        self.assertEqual(len(list(self.cache().glob("task-*.json"))), 1)
        for data in self.cache().glob("*.json"):
            self.assertNotIn(SECRET, data.read_text(encoding="utf-8"))
        self.assertEqual(self.cli("verify", task, "--if-changed")["status"], "unchanged")

    def test_advisory_reuses_baseline_and_late_commit_invalidates_confirmation(self):
        task = self.start()
        self.write("one", "first local change")
        self.assertIn(task, self.hook("Stop")["systemMessage"])
        self.assertEqual(self.hook("Stop"), {})  # No continuation/block and no repeated reminder.
        self.assertEqual(self.start(turn="two"), task)
        self.write("two", "late change")
        self.git(self.root, "add", ".")
        self.commit(self.root)
        self.assertEqual(self.hook("Stop", turn="two"), {})
        review = self.confirm(task)
        self.assertEqual(set(review["paths"]), {"one", "two"})
        self.write("one", "later writer")
        self.git(self.root, "add", ".")
        self.commit(self.root)
        self.assertIn(task, self.hook("Stop", turn="two")["systemMessage"])
        self.assertEqual(self.cli("verify", task, code=2)["status"], "stale")
        self.confirm(task)
        self.assertEqual(self.hook("Stop", turn="two"), {})
        self.assertNotEqual(self.start(turn="three"), task)

    def test_strict_gate_continuation_keeps_baseline_and_never_loops(self):
        self.write(".apex-guard.toml", '[codex_hook]\ngate="stop"\n')
        task = self.start()
        self.write("changed", "first")
        out = self.hook("Stop", stop_hook_active=False)
        self.assertEqual(out["decision"], "block")
        self.assertIn(task, out["reason"])
        self.assertEqual(self.start(turn="continuation", prompt=out["reason"]), task)
        self.assertEqual(self.hook("Stop", turn="one"), {})
        self.assertEqual(self.hook("Stop", turn="continuation", stop_hook_active=True), {})
        self.write("changed", "second")
        self.confirm(task)
        self.assertEqual(self.hook("Stop", turn="continuation", stop_hook_active=True), {})

    def test_project_owned_manual_review_optout_does_not_create_cache(self):
        self.write(".apex-guard.toml", '[codex_hook]\nowner="project"\n')
        self.assertEqual(self.hook("UserPromptSubmit"), {})
        self.assertEqual(self.hook("Stop"), {})
        self.assertFalse(self.cache().exists())

    def test_only_matching_project_delivery_protocol_takes_precedence(self):
        self.write("tools/ci/doc_guard/hooks.py", "# fixture")
        self.write("tools/ci/doc_guard/__main__.py", "# fixture")
        def spec(command, windows=None):
            handler={"type":"command","command":command}
            if windows:
                handler["commandWindows"]=windows
            return [{"hooks":[handler]}]
        unrelated=spec("echo unrelated")
        real=spec("uv run --offline python -m tools.ci.doc_guard hook",
                  "uv run python -c \"sys.argv=['doc_guard','hook'];runpy.run_module('tools.ci.doc_guard',run_name='__main__')\"")
        for name, hooks, expected_skip in (
            ("unrelated", {"UserPromptSubmit": unrelated, "Stop": unrelated}, False),
            ("partial", {"UserPromptSubmit": real, "Stop": unrelated}, False),
            ("known", {"UserPromptSubmit": real, "Stop": real}, True),
        ):
            self.write(".codex/hooks.json", json.dumps({"hooks":hooks}))
            result=self.hook("UserPromptSubmit",session=name)
            self.assertEqual(result=={}, expected_skip)
        # A known-looking command without the actual protocol is not enough.
        (self.root / "tools/ci/doc_guard/hooks.py").unlink()
        self.assertIn("hookSpecificOutput", self.hook("UserPromptSubmit",session="missing"))

    def test_two_sessions_and_linked_worktree_are_isolated(self):
        a=self.start(session="a")
        b=self.start(session="b")
        self.assertNotEqual(a,b)
        linked=self.temp / "linked"
        self.git(self.root,"worktree","add","-b","linked",str(linked))
        c=self.start(session="a",root=linked)
        # Identical IDs may be used safely because the actual Git metadata is separate.
        self.assertEqual(c,a)
        self.assertNotEqual(self.cache(),self.cache(linked))
        (linked/"new").touch()
        self.assertEqual(self.hook("Stop",session="a"),{})
        self.assertIn(c,self.hook("Stop",session="a",root=linked)["systemMessage"])
        self.assertEqual(self.hook("Stop",session="b"),{})
        self.assertEqual(self.cli("hook",payload=self.payload("Stop",root=linked)),{})

    def test_nested_worktree_belongs_to_its_own_checkout(self):
        linked = self.root / "auxiliary trees" / "feature"
        self.git(self.root, "worktree", "add", "-b", "child", str(linked))
        (linked / "original").write_text("child only")
        parent = self.start()
        child = self.start(root=linked)
        (linked / "pending").touch()
        self.assertEqual(self.hook("Stop"), {})
        self.assertIn(child, self.hook("Stop", root=linked)["systemMessage"])
        self.assertEqual(self.confirm(child, root=linked)["paths"], ["pending"])
        self.write("auxiliary trees/sibling", "parent change")
        self.assertEqual(self.confirm(parent)["paths"], ["auxiliary trees/sibling"])

        # A stale registration cannot bless a foreign repository at that same path.
        linked.rename(linked.with_name("moved"))
        self.git(self.root, "init", "-q", str(linked))
        self.assertIn("nested", self.cli("begin", "foreign", code=3)["reason"].lower())

    def test_unknown_repository_submodule_and_conflict_require_review(self):
        foreign = self.repo("external")
        self.git(self.root, "-c", "protocol.file.allow=always", "submodule", "add", str(foreign), "vendor")
        self.commit(self.root)
        self.cli("begin", "clean")
        (self.root / "vendor" / "original").write_text("local edits")
        self.assertIn("dirty submodule", self.cli("begin", "sub", code=3)["reason"].lower())
        self.git(self.root / "vendor", "restore", "original")
        self.git(self.root, "switch", "-c", "side")
        self.write("original", "side")
        self.git(self.root, "add", "original")
        self.commit(self.root)
        self.git(self.root, "switch", "-")
        self.write("original", "main")
        self.git(self.root, "add", "original")
        self.commit(self.root)
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(self.root, "merge", "--no-commit", "side")
        self.assertIn("unmerged", self.cli("begin", "conflict", code=3)["reason"].lower())

    def test_non_git_and_missing_tools_fail_open_without_payload(self):
        non_git=self.temp/"plain"
        non_git.mkdir()
        self.assertEqual(self.hook("UserPromptSubmit",root=non_git),{})
        env=os.environ.copy()
        env["PATH"]=""
        result=self.cli("hook",payload=self.payload("UserPromptSubmit"),env=env)
        self.assertIn("could not observe", result["systemMessage"])
        self.assertFalse(self.cache().exists())

    def test_timeout_does_not_claim_baseline_or_echo_private_context(self):
        sys.path.insert(0,str(GUARD))
        self.addCleanup(sys.path.remove,str(GUARD))
        import codex_hook
        data=io.TextIOWrapper(io.BytesIO(json.dumps(self.payload("UserPromptSubmit")).encode()))
        original=Path.cwd()
        out=io.StringIO()
        try:
            os.chdir(self.root)
            with patch.object(codex_hook,"guard",side_effect=subprocess.TimeoutExpired(SECRET,4)), \
                    patch.object(codex_hook.sys,"stdin",data), contextlib.redirect_stdout(out):
                self.assertEqual(codex_hook.run_hook(),0)
        finally:
            os.chdir(original)
        self.assertNotIn(SECRET,out.getvalue())
        self.assertIn("could not observe",json.loads(out.getvalue())["systemMessage"])
        self.assertEqual(list(self.cache().glob("task-*.json")),[])

    def test_missing_active_baseline_is_not_recreated_midturn(self):
        task=self.start()
        (self.cache()/f"task-{task}.json").unlink()
        out=self.hook("UserPromptSubmit",turn="two")
        self.assertIn("could not observe",out["systemMessage"])
        self.assertEqual(self.hook("UserPromptSubmit",turn="two"),{})
        self.assertEqual(self.hook("Stop",turn="two"),{})
        self.assertNotEqual(self.start(turn="three"),task)

    def test_git_probe_disables_external_fsmonitor(self):
        sys.path.insert(0,str(GUARD))
        self.addCleanup(sys.path.remove,str(GUARD))
        import workspace
        with patch.object(workspace.subprocess,"check_output",return_value=b"fixture") as call:
            workspace.git(self.root,"status","--short",timeout=1)
        self.assertEqual(call.call_args.args[0][:3], ["git", "-c", "core.fsmonitor=false"])
        self.assertEqual(call.call_args.kwargs["timeout"],1)

    def test_untrusted_policy_is_not_developer_context_or_automatic_checker(self):
        self.write(".apex-guard.toml", '[review]\nrequire_checker=true\n[[rule]]\npaths=["*"]\nskills=["'+SECRET+'"]\n')
        task=self.start()
        self.write("new","changes")
        self.assertIn(task,self.hook("Stop")["systemMessage"])
        self.assertEqual(self.cli("review",task,code=2)["status"],"checker-required")

    def test_install_preserves_other_hooks_and_trust_state(self):
        home=self.temp/"codex-home"
        home.mkdir()
        old={"hooks":{"PostToolUse":[{"matcher":"^Bash$","hooks":[{"type":"command","command":"echo existing"}]}]}}
        (home/"hooks.json").write_text(json.dumps(old))
        trust='[hooks.state."fixture"]\ntrusted_hash="unchanged"\n'
        (home/"config.toml").write_text(trust)
        self.assertEqual(self.cli("install-hook","--codex-home",str(home))["status"],"installed")
        saved=json.loads((home/"hooks.json").read_text())
        self.assertEqual(saved["hooks"]["PostToolUse"], old["hooks"]["PostToolUse"])
        self.assertEqual((home/"config.toml").read_text(),trust)
        self.assertEqual(self.cli("install-hook","--codex-home",str(home))["status"],"already-installed")
        self.assertEqual(len(saved["hooks"]["UserPromptSubmit"]),1)
        self.assertEqual(len(saved["hooks"]["Stop"]),1)
        self.assertEqual(len(json.loads((home/"hooks.json").read_text())["hooks"]["Stop"]),1)
        if os.name=="nt":
            command=saved["hooks"]["UserPromptSubmit"][0]["hooks"][0]["commandWindows"]
            completed=subprocess.run(["pwsh","-NoProfile","-Command",command],cwd=self.root,
                                     input=json.dumps(self.payload("UserPromptSubmit")).encode(),
                                     capture_output=True,timeout=15)
            self.assertEqual(completed.returncode,0,completed.stderr)
            self.assertIn("hookSpecificOutput",json.loads(completed.stdout))

    def test_install_does_not_mix_existing_inline_handlers(self):
        home=self.temp/"inline"
        home.mkdir()
        config='[[hooks.Stop]]\n[[hooks.Stop.hooks]]\ntype="command"\ncommand="existing"\n'
        (home/"config.toml").write_text(config)
        self.assertEqual(self.cli("install-hook","--codex-home",str(home),code=3)["status"],"unavailable")
        self.assertEqual((home/"config.toml").read_text(),config)
        self.assertFalse((home/"hooks.json").exists())


if __name__ == "__main__":
    unittest.main()
