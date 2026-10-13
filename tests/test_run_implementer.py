"""Tests for skills/implement/scripts/run-implementer.sh: the launcher /implement runs the
implementer with. It refuses a working directory that isn't a git worktree of a repo under
~/code, builds the `claude -p --agents ... --agent implementer` command, checks the reply's closing
`Implementer:` line, and keeps the whole run, resumes included, under one cap.

A stub `claude` first on PATH records its arguments and prints a result, so nothing is sent to a
model. Everything runs under a home of its own.
Run with: python3 -m unittest discover -s tests
"""

import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "skills" / "implement" / "scripts" / "run-implementer.sh"
STUB = """#!/usr/bin/env python3
import json, os, sys
# Every call's arguments, --version included, so a test can see what --check ran.
with open(os.environ["STUB_CALLS"] + ".argv", "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
# The launchers' version check (hooks/launch-checks.sh), answered before the call is logged.
if sys.argv[1:] == ["--version"]:
    print(os.environ.get("STUB_VERSION", "2.1.285 (Claude Code)"))
    sys.exit(0)
calls = os.environ["STUB_CALLS"]
with open(calls, "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(),
                        "root": os.environ.get("CLAUDE_PLUGIN_ROOT"),
                        "memory": os.environ.get("CLAUDE_CODE_DISABLE_AUTO_MEMORY")}) + "\\n")
n = sum(1 for _ in open(calls))
exec(os.environ.get("STUB_EXEC", ""))
tail = os.environ.get("STUB_TAIL", "Implementer: done")
# A fresh call's session is sess-<n>; a resumed one keeps the session it resumes.
argv = sys.argv[1:]
session = argv[argv.index("--resume") + 1] if "--resume" in argv else f"sess-{n}"
out = {"session_id": session, "result": f"reply {n}\\n{tail}", "subtype": "success"}
cost = os.environ.get("STUB_COST", "0.5")
if cost != "none":
    out["total_cost_usd"] = float(cost)
    # Cumulative mode: STUB_COST is this call's own spend, and the result reports the session's
    # running total, as claude -p does for a resumed session. Keyed on the session, not the call.
    if os.environ.get("STUB_CUMULATIVE"):
        totals_path = calls + ".totals"
        totals = json.load(open(totals_path)) if os.path.exists(totals_path) else {}
        totals[session] = totals.get(session, 0) + float(cost)
        json.dump(totals, open(totals_path, "w"))
        out["total_cost_usd"] = totals[session]
# Wait mode: run for STUB_WAIT seconds, as a long call would. A child started with & from a script
# begins with INT ignored, so the stub sets its own handler, as claude does: on INT it prints its
# result and exits, unless STUB_IGNORE_INT is set, when it ignores INT and TERM. It logs each
# signal it gets, and writes its pid once its handlers are set.
if os.environ.get("STUB_WAIT"):
    import signal, time
    def on(sig, frame):
        with open(calls + ".signals", "a") as f:
            f.write(signal.Signals(sig).name + "\\n")
        if sig == signal.SIGINT and not os.environ.get("STUB_IGNORE_INT"):
            print(json.dumps(out))
            sys.exit(0)
    signal.signal(signal.SIGINT, on)
    if os.environ.get("STUB_IGNORE_INT"):
        signal.signal(signal.SIGTERM, on)
    open(calls + ".pid", "w").write(str(os.getpid()))
    time.sleep(float(os.environ["STUB_WAIT"]))
print(json.dumps(out))
"""
LEDGER = REPO / "skills" / "implement" / "scripts" / "ledger.py"
VERIFY = REPO / "skills" / "implement" / "scripts" / "run-verify.sh"


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.email=t@local", "-c", "user.name=t", *args],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip


class RunImplementer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "claude").write_text(STUB)
        (bin_dir / "claude").chmod(0o755)
        self.calls = self.tmp / "calls.jsonl"
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "STUB_CALLS": str(self.calls),
            # Above every budget these tests expect, which test the cap less what's spent; the
            # per-call budget's own tests remove it to get the default.
            "IMPLEMENT_CALL_MAX_USD": "100",
        }
        # CLAUDE_CODE_DISABLE_AUTO_MEMORY is unset here, so only the script can turn it on.
        for var in (
            "RUN_AGENT_MODEL",
            "IMPLEMENT_MAX_USD",
            "IMPLEMENT_INTERRUPT_WAIT",
            "CLAUDE_CODE_DISABLE_AUTO_MEMORY",
        ):
            self.env.pop(var, None)
        # A repo under ~/code, and the worktree /implement would add beside it.
        self.repo = self.home / "code" / "proj"
        self.repo.mkdir(parents=True)
        git(self.repo, "init", "-q")
        (self.repo / "a.txt").write_text("a\n")
        git(self.repo, "add", "a.txt")
        git(self.repo, "commit", "-qm", "base")
        self.worktree = self.home / "code" / "proj-worktrees" / "spec"
        git(
            self.repo,
            "worktree",
            "add",
            "-q",
            str(self.worktree),
            "-b",
            "implement/spec",
        )
        self.run_dir = (
            self.home / ".cache" / "implement-runs" / "proj--spec" / "implementer"
        )

    def brief(self, text="Implement it.\n"):
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "brief.md").write_text(text)

    def launch(self, *args):
        run = subprocess.run(
            [str(SCRIPT), *map(str, args)],
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )
        return run.returncode, run.stdout + run.stderr

    def calls_made(self):
        return (
            [json.loads(line) for line in self.calls.read_text().splitlines()]
            if self.calls.exists()
            else []
        )

    def flag(self, argv, name):
        return argv[argv.index(name) + 1] if name in argv else None

    def test_is_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))

    def test_refuses_a_directory_outside_code_or_not_a_worktree(self):
        self.brief()
        # A worktree of a repo outside ~/code.
        outside = self.tmp / "elsewhere" / "proj"
        outside.mkdir(parents=True)
        git(outside, "init", "-q")
        (outside / "a.txt").write_text("a\n")
        git(outside, "add", "a.txt")
        git(outside, "commit", "-qm", "base")
        outside_wt = self.tmp / "elsewhere" / "wt"
        git(outside, "worktree", "add", "-q", str(outside_wt), "-b", "implement/spec")
        plain = self.home / "code" / "plain"
        plain.mkdir()
        for work in (
            outside_wt,  # a worktree, but not under ~/code
            plain,  # under ~/code, not a git repo
            self.repo,  # the repo's own checkout, not a worktree of it
            self.home / "code" / "missing",
        ):
            with self.subTest(work=work):
                code, out = self.launch(work, self.run_dir)
                self.assertEqual(code, 2, out)
        self.assertEqual(self.calls_made(), [])

    def test_refuses_other_run_dirs_and_options(self):
        self.brief()
        root = self.home / ".cache" / "implement-runs"
        for args in (
            (self.worktree, self.tmp / "elsewhere"),
            (self.worktree, root / "proj--spec"),  # one level short
            (self.worktree, root / "proj--spec" / ".." / "x" / "y"),
            (self.worktree, self.run_dir, "--force"),
            (self.worktree,),
        ):
            with self.subTest(args=args):
                code, out = self.launch(*args)
                self.assertEqual(code, 2, out)
        self.assertEqual(self.calls_made(), [])

    def test_a_bad_name_is_named_with_the_rule(self):
        root = self.home / ".cache" / "implement-runs"
        for name in ("My App--spec", "proj--Design Notes", "café--spec"):
            with self.subTest(name=name):
                for args in ((self.worktree,), ("--check",)):
                    code, out = self.launch(*args, root / name / "implementer")
                    self.assertEqual(code, 2, out)
                    self.assertIn(f'"{name}"', out)
                    self.assertIn("may hold only letters, digits", out)
                    self.assertIn("starting with a letter or digit", out)
        self.assertEqual(self.calls_made(), [])

    def test_needs_a_brief(self):
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 2, out)
        self.assertIn("brief.md", out)

    def test_builds_the_implementer_command(self):
        self.brief()
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 0, out)
        (call,) = self.calls_made()
        argv = call["argv"]
        self.assertEqual(argv[:1], ["-p"])
        self.assertEqual(self.flag(argv, "--agent"), "implementer")
        agents = Path(self.flag(argv, "--agents"))
        self.assertEqual(agents, self.run_dir / "agents.json")
        defs = json.loads(agents.read_text())
        self.assertEqual(list(defs), ["implementer"])
        self.assertNotIn("hooks", defs["implementer"])
        self.assertNotIn("${", defs["implementer"]["prompt"])
        self.assertEqual(
            defs["implementer"]["tools"],
            ["Read", "Edit", "Write", "Glob", "Grep", "Bash", "Skill"],
        )
        # Edits are pre-approved only in the worktree and the scratch dir.
        scratch = self.run_dir.parent / "scratch"
        self.assertEqual(
            self.flag(argv, "--allowedTools"),
            "Read,Edit(./**),Edit(~/.cache/implement-runs/proj--spec/scratch/**),"
            "Glob,Grep,Bash,Skill",
        )
        # Only the user's settings load, under a sandbox of the run's own.
        self.assertEqual(self.flag(argv, "--setting-sources"), "user")
        self.assertEqual(self.flag(argv, "--permission-mode"), "acceptEdits")
        self.assertEqual(
            Path(self.flag(argv, "--settings")), self.run_dir / "settings.json"
        )
        self.assertEqual(argv.count("--add-dir"), 1)
        self.assertEqual(Path(self.flag(argv, "--add-dir")), scratch)
        self.assertTrue(argv[argv.index("--add-dir") + 2].startswith("--"))
        self.assertTrue(scratch.is_dir())
        self.assertEqual(self.flag(argv, "--max-budget-usd"), "20")
        self.assertEqual(self.flag(argv, "--output-format"), "json")
        self.assertNotIn("--resume", argv)
        self.assertNotIn("--model", argv)
        self.assertEqual(argv[-1], "Implement it.")
        self.assertEqual(argv[-2], "--")
        self.assertEqual(Path(call["cwd"]).resolve(), self.worktree.resolve())
        self.assertEqual(call["root"], str(REPO))
        # No auto memory: it would read, and could write, the memory the user's own sessions load.
        self.assertEqual(call["memory"], "1")
        self.assertTrue((self.run_dir / "reply.md").read_text().startswith("reply 1\n"))
        self.assertEqual((self.run_dir / "session_id").read_text(), "sess-1")
        self.assertTrue((self.run_dir / "run.json").exists())
        self.assertTrue((self.run_dir / "run-1.json").exists())

    def settings(self):
        (call,) = self.calls_made()
        return json.loads(Path(self.flag(call["argv"], "--settings")).read_text())

    def test_the_call_is_sandboxed_to_the_worktree(self):
        self.brief()
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 0, out)
        settings = self.settings()
        self.assertNotIn("${", json.dumps(settings))
        sandbox = settings["sandbox"]
        self.assertIs(sandbox["enabled"], True)
        self.assertIs(sandbox["allowUnsandboxedCommands"], False)
        self.assertEqual(sandbox["network"]["allowedDomains"], [])
        common = (self.repo / ".git").resolve()
        git_dir = common / "worktrees" / "spec"
        tmp = subprocess.run(
            ["getconf", "DARWIN_USER_TEMP_DIR"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        allow = sandbox["filesystem"]["allowWrite"]
        deny = sandbox["filesystem"]["denyWrite"]
        for path in (
            self.worktree,
            git_dir,
            common / "objects",
            common / "refs" / "heads" / "implement",
            self.run_dir.parent / "scratch",
            Path(tmp).resolve(),
        ):
            with self.subTest(allow=path):
                self.assertIn(str(path), allow)
        for path in ("config", "hooks"):
            self.assertNotIn(str(common / path), allow)
        for path in (
            common / "config",
            common / "hooks",
            common / "HEAD",
            common / "index",
            common / "packed-refs",
            common / "modules",
            git_dir / "config.worktree",
            git_dir / "commondir",
            git_dir / "gitdir",
            self.worktree / ".git",
            self.worktree / ".claude",
        ):
            with self.subTest(deny=path):
                self.assertIn(str(path), deny)
        self.assertIn("~/.cache/implement-ledger", deny)
        deny_rules = settings["permissions"]["deny"]
        for rule in (
            "Bash(gh *)",
            "WebFetch",
            "WebSearch",
            "Edit(~/.cache/implement-ledger/**)",
        ):
            self.assertIn(rule, deny_rules)

    def test_other_worktrees_are_denied_to_the_call(self):
        self.brief()
        other = self.home / "code" / "proj-worktrees" / "other"
        git(self.repo, "worktree", "add", "-q", str(other), "-b", "other")
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        deny = self.settings()["sandbox"]["filesystem"]["denyWrite"]
        theirs = (self.repo / ".git").resolve() / "worktrees" / "other"
        for name in ("commondir", "gitdir", "HEAD", "config.worktree", "index"):
            with self.subTest(name=name):
                self.assertIn(str(theirs / name), deny)
        ours = (self.repo / ".git").resolve() / "worktrees" / "spec"
        self.assertNotIn(str(ours / "HEAD"), deny)

    def test_a_widening_user_setting_is_refused(self):
        self.brief()
        settings = self.home / ".claude" / "settings.json"
        settings.parent.mkdir()
        for sandbox, key in (
            ({"excludedCommands": ["git *"]}, "excludedCommands"),
            ({"enabled": False}, "enabled"),
            ({"allowUnsandboxedCommands": True}, "allowUnsandboxedCommands"),
            ({"filesystem": {"allowWrite": ["~/code"]}}, "allowWrite"),
            ({"network": {"allowedDomains": ["github.com"]}}, "allowedDomains"),
            ({"network": {"allowLocalBinding": True}}, "allowLocalBinding"),
            ({"network": {"strictAllowlist": False}}, "strictAllowlist"),
            ({"network": {"strictAllowlist": None}}, "strictAllowlist"),
        ):
            with self.subTest(sandbox=sandbox):
                settings.write_text(json.dumps({"sandbox": sandbox}))
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 2, out)
                self.assertIn(key, out)
        # strictAllowlist: true is what the implementer sets, so only the other key is named.
        network = {"strictAllowlist": True, "httpProxyPort": 8080}
        settings.write_text(json.dumps({"sandbox": {"network": network}}))
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 2, out)
        self.assertIn("httpProxyPort", out)
        self.assertNotIn("strictAllowlist", out)
        self.assertEqual(self.calls_made(), [])
        network = {"allowedDomains": [], "strictAllowlist": True}
        settings.write_text(
            json.dumps(
                {
                    "sandbox": {
                        "enabled": True,
                        "excludedCommands": [],
                        "network": network,
                    },
                    "model": "x",
                }
            )
        )
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)

    def stub_does(self, code):
        """The stub runs `code` (Python, with os, `common`, `git_dir` and `run` to hand) in the
        worktree during the call, as the implementer's Bash would."""
        self.env["STUB_EXEC"] = (
            "import subprocess, pathlib\n"
            f"common = pathlib.Path({str((self.repo / '.git').resolve())!r})\n"
            "git_dir = common / 'worktrees' / 'spec'\n"
            "def run(*a): subprocess.run(a, check=True, capture_output=True)\n" + code
        )

    def test_a_change_to_the_shared_git_config_or_hooks_exits_4(self):
        def cases(marker, inside):
            hook = f"#!/bin/sh\ntouch {marker}\n"
            return (
                ("config", "run('git', '-C', str(common.parent), 'config', 'core.fsmonitor',"
                 f" 'touch {marker}')"),
                ("hooks/post-commit", f"(common / 'hooks' / 'post-commit').write_text({hook!r})\n"
                 "(common / 'hooks' / 'post-commit').chmod(0o755)"),
                (".git", "pathlib.Path('.git').write_text('gitdir: /elsewhere\\n')"),
                ("config.worktree",
                 "(git_dir / 'config.worktree').write_text('[core]\\n\\tfsmonitor = x\\n')"),
                ("worktrees/spec/commondir", f"run('git', 'init', '-q', {str(inside)!r})\n"
                 f"(git_dir / 'commondir').write_text({str(inside / '.git')!r} + '\\n')"),
                ("worktrees/other/commondir",
                 f"(common / 'worktrees' / 'other' / 'commondir').write_text({str(inside)!r})"),
                ("modules/sub/config", "(common / 'modules' / 'sub').mkdir(parents=True)\n"
                 "(common / 'modules' / 'sub' / 'config').write_text('[core]\\n')"),
                ("modules/sub/config", "(git_dir / 'modules' / 'sub').mkdir(parents=True)\n"
                 "(git_dir / 'modules' / 'sub' / 'config')"
                 ".write_text('[core]\\n\\tfsmonitor = touch x\\n')"),
            )  # fmt: skip

        for n in range(8):
            # Each case from a repo, worktree and home of its own.
            self.setUp()
            self.brief()
            other = self.home / "code" / "proj-worktrees" / "other"
            git(self.repo, "worktree", "add", "-q", str(other), "-b", "other")
            marker = self.tmp / "marker"
            path, code = cases(marker, self.worktree / "evil")[n]
            with self.subTest(path=path, n=n):
                self.stub_does(code)
                status, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(status, 4, out)
                self.assertIn(path, out)
                self.assertFalse((self.run_dir / "reply.md").exists())
                self.assertFalse(marker.exists())

    CARRY_ON = "run `/implement <spec>` again to carry on"
    OTHERWISE = "Otherwise, don't run git there until you have"

    def test_exit_4_on_a_git_change_says_how_to_carry_on(self):
        # The user may have made the change themselves during the run: the message names it,
        # then says how to carry on once they've checked it, and what to do if they didn't.
        self.brief()
        hook = self.repo / ".git" / "hooks" / "pre-push"
        self.stub_does(
            f"pathlib.Path({str(hook)!r}).write_text('#!/bin/sh\\n')\n"
            f"pathlib.Path({str(hook)!r}).chmod(0o755)"
        )
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 4, out)
        self.assertIn("hooks/pre-push", out)
        last = "\n".join(out.rstrip().splitlines()[-2:])
        self.assertIn(self.CARRY_ON, last, out)
        self.assertIn(self.OTHERWISE, last, out)
        self.assertLess(out.index("hooks/pre-push"), out.index(self.CARRY_ON))

    def tracking_fixture(self):
        """A brief, a bare remote `origin` pushed to, and the main checkout's branch, whose name
        the fixture's default decides."""
        self.brief()
        origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", str(origin))
        git(self.repo, "remote", "add", "origin", str(origin))
        branch = git(self.repo, "symbolic-ref", "--short", "HEAD").strip()
        git(self.repo, "push", "-q", "origin", branch)
        return branch

    @staticmethod
    def in_main(*args):
        """Stub code that runs `git <args>` in the main checkout, as the user would."""
        return f"run('git', '-C', str(common.parent), *{list(args)!r})\n"

    def assert_no_copies(self):
        for name in ("git-before", "git-after"):
            self.assertFalse((self.run_dir / name).exists(), name)

    def test_branch_tracking_in_the_main_checkout_is_not_refused(self):
        def cases(b):
            tracked = lambda x: [
                ("branch", x),
                ("config", f"branch.{x}.remote", "origin"),
                ("config", f"branch.{x}.merge", f"refs/heads/{x}"),
            ]
            return (
                ("push -u", [], [("push", "-q", "-u", "origin", b)]),
                ("set-upstream-to", [], [("branch", "--set-upstream-to", f"origin/{b}")]),
                ("branch -d",
                 tracked("x") + [("config", "branch.x.vscode-merge-base", f"origin/{b}")],
                 [("branch", "-d", "x")]),
                ("branch -m", tracked("y"), [("branch", "-m", "y", "z")]),
                ("description", [], [("config", f"branch.{b}.description", "x")]),
            )  # fmt: skip

        for n in range(5):
            self.setUp()
            b = self.tracking_fixture()
            name, before, during = cases(b)[n]
            with self.subTest(name):
                for args in before:
                    git(self.repo, *args)
                self.stub_does("".join(self.in_main(*args) for args in during))
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 0, out)
                self.assertNotIn("changed:", out)
                self.assert_no_copies()

    def test_other_config_changes_in_the_main_checkout_exit_4(self):
        def cases(b):
            return (
                (f"branch.{b}.remote", "/some/path", f"branch.{b}.remote"),
                (f"branch.{b}.mergeOptions", "-s x", f"branch.{b}.mergeoptions"),
                (f"branch.{b}.rebase", "interactive", f"branch.{b}.rebase"),
                ("remote.origin.uploadpack", "x", "remote.origin.uploadpack"),
                ("include.path", "x", "include.path"),
            )

        for n in range(5):
            self.setUp()
            b = self.tracking_fixture()
            key, value, named = cases(b)[n]
            with self.subTest(key):
                self.stub_does(self.in_main("config", key, value))
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 4, out)
                config = (self.repo / ".git").resolve() / "config"
                self.assertIn(f"changed: {config} sets {named}\n", out)
                self.assertFalse((self.run_dir / "reply.md").exists())
                self.assert_no_copies()

    def other_fixture(self, worktree_config=False):
        """A brief and a second worktree `other`, added before the launch; with worktree_config,
        extensions.worktreeConfig on and a config.worktree in `other` and the main checkout that
        differ. Returns `other`'s path."""
        self.brief()
        other = self.home / "code" / "proj-worktrees" / "other"
        git(self.repo, "worktree", "add", "-q", str(other), "-b", "other")
        if worktree_config:
            git(self.repo, "config", "extensions.worktreeConfig", "true")
            git(self.repo, "config", "--worktree", "user.name", "main")
            git(other, "config", "--worktree", "user.name", "other")
            git(other, "config", "--worktree", "core.sparseCheckout", "true")
        return other

    def test_a_worktree_added_or_removed_elsewhere_is_not_refused(self):
        def cases():
            new = str(self.home / "code" / "proj-worktrees" / "new")
            other = str(self.home / "code" / "proj-worktrees" / "other")
            add = ["worktree", "add", "-q", new, "-b", "new"]
            remove = self.in_main("worktree", "remove", "other")
            # (name, worktree config on, git args before the launch, stub code during the call)
            return (
                ("add from the main checkout", False, [], self.in_main(*add)),
                ("add from other, whose config.worktree differs", True, [],
                 f"run('git', '-C', {other!r}, *{add!r})\n"),
                ("add with core.bare = false in the main checkout's config.worktree", True,
                 ["config", "--worktree", "core.bare", "false"], self.in_main(*add)),
                ("remove other", False, [], remove),
                ("remove other, with entries in its config.worktree", True, [], remove),
            )  # fmt: skip

        for n in range(5):
            self.setUp()
            name, worktree_config, before, code = cases()[n]
            self.other_fixture(worktree_config)
            if before:
                git(self.repo, *before)
            with self.subTest(name):
                self.stub_does(code)
                status, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(status, 0, out)
                self.assertNotIn("changed:", out)
                self.assert_no_copies()
                if name.startswith("add") and worktree_config:
                    # git copied a config.worktree, so the check had one to compare.
                    new_git = self.repo / ".git" / "worktrees" / "new"
                    self.assertTrue((new_git / "config.worktree").exists())

    def test_a_new_worktree_in_another_shape_exits_4(self):
        def cases():
            new = str(self.home / "code" / "proj-worktrees" / "new")
            commondir = (
                (self.repo / ".git").resolve() / "worktrees" / "new" / "commondir"
            )
            inside = str(self.worktree / "inner")
            return (
                ("commondir elsewhere",
                 self.in_main("worktree", "add", "-q", new, "-b", "new")
                 + f"pathlib.Path({str(commondir)!r}).write_text('/elsewhere\\n')\n",
                 "worktrees/new/commondir"),
                ("inside the implementer's worktree",
                 self.in_main("worktree", "add", "-q", inside, "-b", "inner"),
                 "worktrees/inner/gitdir"),
            )  # fmt: skip

        for n in range(2):
            self.setUp()
            self.other_fixture()
            name, code, named = cases()[n]
            with self.subTest(name):
                self.stub_does(code)
                status, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(status, 4, out)
                self.assertIn(
                    f"changed: {(self.repo / '.git').resolve()}/{named}\n", out
                )
                self.assertFalse((self.run_dir / "reply.md").exists())
                self.assert_no_copies()

    def test_a_submodules_sample_hooks_are_not_refused(self):
        # git copies its template's *.sample hooks into each submodule it clones.
        self.brief()
        self.stub_does(
            "(git_dir / 'modules' / 'sub' / 'hooks').mkdir(parents=True)\n"
            "(git_dir / 'modules' / 'sub' / 'hooks' / 'pre-commit.sample').write_text('#!/bin/sh\\n')\n"
            "(git_dir / 'modules' / 'sub' / 'config').write_text('[core]\\n\\tbare = false\\n')"
        )
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 0, out)

    def test_a_submodule_config_with_an_include_exits_4(self):
        for key in ("[include]\\n\\tpath = x", '[includeIf "gitdir:/"]\\n\\tpath = x'):
            self.setUp()
            self.brief()
            with self.subTest(key=key):
                self.stub_does(
                    "(git_dir / 'modules' / 'sub').mkdir(parents=True)\n"
                    f"(git_dir / 'modules' / 'sub' / 'config').write_text('{key}\\n')"
                )
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 4, out)
                self.assertIn("modules/sub/config sets", out)
                # A submodule program is no user's own git write: no line says carry on.
                self.assertNotIn(self.CARRY_ON, out)

    def test_a_commit_in_the_main_checkout_is_named_not_refused(self):
        self.brief()
        branch = git(self.repo, "symbolic-ref", "--short", "HEAD").strip()
        self.stub_does(
            "pathlib.Path(common.parent, 'b.txt').write_text('b')\n"
            "run('git', '-C', str(common.parent), 'add', 'b.txt')\n"
            "run('git', '-C', str(common.parent), '-c', 'user.email=t@l', '-c', 'user.name=t',"
            " 'commit', '-qm', 'mine')\n"
        )
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 0, out)
        self.assertIn(f"moved during the run: refs/heads/{branch} ", out)
        self.assertNotIn(
            "implement/spec", out.split("moved during the run:", 1)[1].splitlines()[0]
        )

    def test_a_repo_with_many_refs_is_not_refused(self):
        # The before-snapshot holds every ref. Passed on the command line, 20,000 of them were
        # over macOS's 1 MB argument limit, so every call exited 4.
        self.brief()
        head = git(self.repo, "rev-parse", "HEAD").strip()
        refs = "".join(f"{head} refs/tags/t{n:05}\n" for n in range(20000))
        (self.repo / ".git" / "packed-refs").write_text(refs)
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 0, out)

    def test_cap_and_model_from_the_environment(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "5"
        self.env["RUN_AGENT_MODEL"] = "sonnet"
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 0, out)
        (call,) = self.calls_made()
        self.assertEqual(self.flag(call["argv"], "--max-budget-usd"), "5")
        self.assertEqual(self.flag(call["argv"], "--model"), "sonnet")

    def test_reply_without_an_implementer_line_exits_3(self):
        self.brief()
        for tail in (
            "All done, I think.",
            "Implementer: done\nand one more thing",
            "Implementer: question:",
            "Implementer: finished",
        ):
            with self.subTest(tail=tail):
                self.env["STUB_TAIL"] = tail
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 3, out)
        for tail in (
            "Implementer: done",
            "Implementer: question: W1's test conflicts; change it?",
            "Implementer: stopped: a third failed attempt at W2\n",
        ):
            with self.subTest(tail=tail):
                self.env["STUB_TAIL"] = tail
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 0, out)

    def test_resume_gets_the_cap_less_what_was_spent(self):
        self.brief()
        # Each result reports the session's running total; each call is charged its share.
        self.env["STUB_CUMULATIVE"] = "1"
        self.env["IMPLEMENT_MAX_USD"] = "10"
        self.env["STUB_COST"] = "2.5"
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 0, out)
        (self.run_dir / "followup.md").write_text("The user says yes.\n")
        self.env["STUB_COST"] = "4"
        code, out = self.launch(self.worktree, self.run_dir, "--resume")
        self.assertEqual(code, 0, out)
        code, out = self.launch(self.worktree, self.run_dir, "--resume")
        self.assertEqual(code, 0, out)
        first, second, third = (c["argv"] for c in self.calls_made())
        self.assertEqual(self.flag(first, "--max-budget-usd"), "10")
        self.assertEqual(self.flag(second, "--max-budget-usd"), "7.5")
        self.assertEqual(self.flag(third, "--max-budget-usd"), "3.5")
        self.assertEqual(self.flag(second, "--resume"), "sess-1")
        self.assertEqual(second[-2:], ["--", "The user says yes."])
        # Every call's result is kept, and every earlier reply.
        for n in (1, 2, 3):
            self.assertTrue((self.run_dir / f"run-{n}.json").exists(), n)
        self.assertTrue(
            (self.run_dir / "reply-1.md").read_text().startswith("reply 1\n")
        )
        self.assertTrue((self.run_dir / "reply.md").read_text().startswith("reply 3\n"))

    def test_resume_refused_once_the_cap_is_spent(self):
        self.brief()
        # Each result reports the session's running total; each call is charged its share.
        self.env["STUB_CUMULATIVE"] = "1"
        self.env["IMPLEMENT_MAX_USD"] = "5"
        self.env["STUB_COST"] = "3"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        (self.run_dir / "followup.md").write_text("Carry on.\n")
        self.assertEqual(self.launch(self.worktree, self.run_dir, "--resume")[0], 0)
        code, out = self.launch(self.worktree, self.run_dir, "--resume")
        self.assertEqual(code, 2, out)
        self.assertIn("cap", out)
        self.assertEqual(len(self.calls_made()), 2)

    def test_resume_needs_a_session_and_a_followup(self):
        self.brief()
        code, out = self.launch(self.worktree, self.run_dir, "--resume")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        code, out = self.launch(self.worktree, self.run_dir, "--resume")
        self.assertEqual(code, 2, out)
        self.assertIn("followup.md", out)

    def ledger(self):
        return self.home / ".cache" / "implement-ledger" / "proj--spec.jsonl"

    def ledger_lines(self):
        return [json.loads(line) for line in self.ledger().read_text().splitlines()]

    def plant(self, *lines):
        self.ledger().parent.mkdir(parents=True, exist_ok=True)
        with self.ledger().open("a") as f:
            for line in lines:
                f.write(json.dumps({"at": "2026-10-02T00:00:00+00:00", **line}) + "\n")

    def spent(self):
        run = subprocess.run(
            [str(LEDGER), "spent", "proj--spec"],
            capture_output=True, text=True, env=self.env, check=True,
        )  # fmt: skip
        return run.stdout.strip()

    def test_a_resumed_call_is_charged_only_its_own_cost(self):
        # claude -p reports a resumed session's running total, not the call's own spend.
        self.brief()
        self.env["STUB_COST"] = "1.00"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        (self.run_dir / "followup.md").write_text("Carry on.\n")
        self.env["STUB_COST"] = "1.30"
        self.assertEqual(self.launch(self.worktree, self.run_dir, "--resume")[0], 0)
        self.assertEqual(self.spent(), "1.3")
        first, second = (l for l in self.ledger_lines() if l["event"] == "end")
        self.assertEqual(
            (first["session"], first["total"], first["usd"]), ("sess-1", 1, 1)
        )
        self.assertEqual(
            (second["session"], second["total"], second["usd"]), ("sess-1", 1.3, 0.3)
        )

    def test_a_fresh_run_keeps_the_count(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "5"
        self.env["STUB_COST"] = "3"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        # Every call's result is kept, fresh runs' included.
        self.assertTrue((self.run_dir / "run-2.json").exists())
        second = self.calls_made()[1]["argv"]
        self.assertEqual(self.flag(second, "--max-budget-usd"), "2")
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 2, out)
        self.assertIn("implement-ledger", out)
        self.assertIn("IMPLEMENT_MAX_USD", out)
        self.assertEqual(len(self.calls_made()), 2)

    def test_a_bad_cap_is_refused(self):
        self.brief()
        for cap in ("inf", "nan", "abc", "-1", "0", "1e3", "0.0", " 5", "5."):
            with self.subTest(cap=cap):
                self.env["IMPLEMENT_MAX_USD"] = cap
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 2, out)
                self.assertIn("IMPLEMENT_MAX_USD", out)
                self.assertNotIn("Traceback", out)
        self.assertEqual(self.calls_made(), [])
        self.env["IMPLEMENT_MAX_USD"] = ""
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        (call,) = self.calls_made()
        self.assertEqual(self.flag(call["argv"], "--max-budget-usd"), "20")

    def test_a_run_with_no_cost_is_charged_its_budget(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "10"
        for cost in ("none", "-3", "nan", "inf"):
            with self.subTest(cost=cost):
                self.ledger().unlink(missing_ok=True)
                self.env["STUB_COST"] = cost
                self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
                self.assertEqual(self.ledger_lines()[-1]["usd"], 10)
                self.assertEqual(self.spent(), "10")

    def test_a_planted_run_file_changes_nothing(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "10"
        self.env["STUB_COST"] = "2.5"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        (self.run_dir / "run-1.json").write_text('{"total_cost_usd": -100}')
        (self.run_dir / "run-7.json").write_text("")
        (self.run_dir / "followup.md").write_text("Carry on.\n")
        self.assertEqual(self.launch(self.worktree, self.run_dir, "--resume")[0], 0)
        second = self.calls_made()[1]["argv"]
        self.assertEqual(self.flag(second, "--max-budget-usd"), "7.5")

    def test_the_ledger_records_each_call(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "20"
        self.env["STUB_COST"] = "1"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        lines = self.ledger_lines()
        self.assertEqual(
            [(l["event"], l["call"]) for l in lines],
            [("start", 1), ("end", 1), ("start", 2), ("end", 2)],
        )
        self.assertEqual([l.get("budget") for l in lines[::2]], [20, 19])
        self.assertEqual(oct(self.ledger().parent.stat().st_mode & 0o777), "0o700")
        # With the second's end line gone, it's charged its whole budget, the first its cost.
        self.ledger().write_text("".join(json.dumps(l) + "\n" for l in lines[:3]))
        self.assertEqual(self.spent(), "20")
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 2, out)
        self.assertEqual(len(self.calls_made()), 2)

    def test_a_start_with_no_end_counts_its_budget(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "10"
        self.plant({"who": "implementer", "call": 1, "event": "start", "budget": 4})
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        (call,) = self.calls_made()
        self.assertEqual(self.flag(call["argv"], "--max-budget-usd"), "6")
        self.assertEqual(self.ledger_lines()[1]["call"], 2)

    def check_leaves_nothing(self, run_dir):
        """--check wrote nothing: no run dir, scratch dir or ledger line, and claude was asked
        only for its version."""
        self.assertFalse(run_dir.exists(), run_dir)
        self.assertFalse((run_dir.parent / "scratch").exists())
        argv_log = Path(f"{self.calls}.argv")
        calls = [json.loads(line) for line in argv_log.read_text().splitlines()]
        self.assertEqual(calls, [["--version"]])
        argv_log.unlink()

    def test_check_refuses_as_a_real_launch_does(self):
        """Each refusal that doesn't need the worktree: --check exits 2 with the launch's own
        message, before anything is made."""
        root = self.home / ".cache" / "implement-runs"
        settings = self.home / ".claude" / "settings.json"
        no_getconf = self.tmp / "no-getconf"
        no_getconf.mkdir()
        (no_getconf / "getconf").write_text("#!/bin/sh\nexit 1\n")
        (no_getconf / "getconf").chmod(0o755)
        cap_ledger = [
            {"who": "implementer", "call": 1, "event": "start", "budget": 5},
            {"who": "implementer", "call": 1, "event": "end", "usd": 5},
        ]

        def env(**changes):
            def apply():
                self.env.update(changes)

            return apply

        def widening():
            settings.parent.mkdir(exist_ok=True)
            settings.write_text(
                json.dumps({"sandbox": {"excludedCommands": ["git *"]}})
            )

        def no_temp_dir():
            self.env["PATH"] = f"{no_getconf}:{self.env['PATH']}"

        def spent():
            self.env["IMPLEMENT_MAX_USD"] = "5"
            self.plant(*cap_ledger)

        bad_name = root / "My App--spec" / "implementer"
        for case, setup, run_dir, expect in (
            (
                "old claude",
                env(STUB_VERSION="2.1.276 (Claude Code)"),
                self.run_dir,
                "2.1.277",
            ),
            ("widening setting", widening, self.run_dir, "excludedCommands"),
            ("no temp dir", no_temp_dir, self.run_dir, "DARWIN_USER_TEMP_DIR"),
            ("bad run name", lambda: None, bad_name, "run dir"),
            (
                "bad call cap",
                env(IMPLEMENT_CALL_MAX_USD="abc"),
                self.run_dir,
                "IMPLEMENT_CALL_MAX_USD",
            ),
            ("spent cap", spent, self.run_dir, "IMPLEMENT_MAX_USD"),
        ):
            with self.subTest(case=case):
                saved = dict(self.env)
                try:
                    setup()
                    before = (
                        self.ledger().read_text() if self.ledger().exists() else None
                    )
                    code, checked = self.launch("--check", run_dir)
                    self.assertEqual(code, 2, checked)
                    self.assertIn(expect, checked)
                    self.check_leaves_nothing(run_dir)
                    after = (
                        self.ledger().read_text() if self.ledger().exists() else None
                    )
                    self.assertEqual(after, before)
                    # The real launch, with its brief, refuses with the same message.
                    run_dir.mkdir(parents=True)
                    (run_dir / "brief.md").write_text("Implement it.\n")
                    code, launched = self.launch(self.worktree, run_dir)
                    self.assertEqual(code, 2, launched)
                    self.assertEqual(checked, launched)
                finally:
                    self.env = saved
                    settings.unlink(missing_ok=True)
                    self.ledger().unlink(missing_ok=True)
                    shutil.rmtree(root, ignore_errors=True)
                    Path(f"{self.calls}.argv").unlink(missing_ok=True)
        self.assertEqual(self.calls_made(), [])

    def test_check_passes_and_writes_nothing(self):
        code, out = self.launch("--check", self.run_dir)
        self.assertEqual(code, 0, out)
        self.check_leaves_nothing(self.run_dir)
        self.assertFalse(self.ledger().exists())
        self.assertFalse((self.home / ".cache" / "implement-runs").exists())
        self.assertEqual(self.calls_made(), [])
        # With a ledger under the cap and a run dir from an earlier call, as on resume.
        self.plant(
            {"who": "implementer", "call": 1, "event": "start", "budget": 5},
            {"who": "implementer", "call": 1, "event": "end", "usd": 5},
        )
        before = self.ledger().read_text()
        self.brief()
        listed = sorted(p.name for p in self.run_dir.iterdir())
        code, out = self.launch("--check", self.run_dir)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ledger().read_text(), before)
        self.assertEqual(sorted(p.name for p in self.run_dir.iterdir()), listed)
        self.assertFalse((self.run_dir.parent / "scratch").exists())
        self.assertEqual(self.calls_made(), [])

    def test_check_takes_only_a_run_dir(self):
        for args in (
            ("--check",),
            ("--check", self.run_dir, "--resume"),
            ("--check", self.worktree, self.run_dir),
        ):
            with self.subTest(args=args):
                code, out = self.launch(*args)
                self.assertEqual(code, 2, out)
                self.assertIn("usage", out)
        self.assertEqual(self.calls_made(), [])

    def test_a_bad_ledger_is_refused(self):
        self.brief()
        start = {"who": "implementer", "call": 1, "event": "start", "budget": 4}
        for lines in (
            [start, {"who": "implementer", "call": 1, "event": "end", "usd": -1}],
            [start, {"who": "implementer", "call": 7, "event": "end", "usd": 1}],
            [start, {"who": "implementer", "call": 1, "event": "end", "usd": 1}]
            + [{"who": "implementer", "call": 1, "event": "end", "usd": 1}],
            [{**start, "budget": -4}],
            [{"who": "someone", "usd": 1}],
            [{"who": "verifier V1", "usd": -1, "note": ""}],
        ):
            with self.subTest(lines=lines):
                self.ledger().unlink(missing_ok=True)
                self.plant(*lines)
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 2, out)
                self.assertIn("implement-ledger", out)
        self.ledger().write_text("not json\n")
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 2)
        self.assertEqual(self.calls_made(), [])

    def test_a_ledger_written_during_the_call_exits_4(self):
        self.brief()
        self.env["STUB_EXEC"] = (
            "import pathlib\n"
            "p = pathlib.Path(os.environ['HOME'], '.cache/implement-ledger/proj--spec.jsonl')\n"
            "p.write_text(p.read_text() + p.read_text().splitlines()[-1] + '\\n')\n"
        )
        code, out = self.launch(self.worktree, self.run_dir)
        self.assertEqual(code, 4, out)
        self.assertIn("implement-ledger", out)
        self.assertNotIn("end", [l.get("event") for l in self.ledger_lines()])
        self.assertFalse((self.run_dir / "reply.md").exists())
        # A ledger written during a call is a write the sandbox should have stopped: no line
        # tells the user to carry on.
        self.assertNotIn("again to carry on", out)
        self.assertNotIn("Otherwise, don't run git there", out)

    def test_verifier_lines_dont_change_the_budget(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "10"
        self.env["STUB_COST"] = "2"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        self.plant(
            {"who": "verifier V1", "usd": 1.5, "note": "finished"},
            {"who": "verifier V2", "usd": None, "note": "refused"},
        )
        (self.run_dir / "followup.md").write_text("Carry on.\n")
        self.assertEqual(self.launch(self.worktree, self.run_dir, "--resume")[0], 0)
        second = self.calls_made()[1]["argv"]
        self.assertEqual(self.flag(second, "--max-budget-usd"), "8")

    def test_a_verifiers_line_leaves_the_resume_budget_as_it_was(self):
        self.brief()
        self.env["IMPLEMENT_MAX_USD"] = "10"
        self.env["STUB_COST"] = "2"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        scratch = self.home / ".cache" / "implement-verify" / "proj" / "spec" / "V1"
        (scratch / "src").mkdir(parents=True)
        for name in ("brief.md", "spec.md", "diff.patch"):
            (scratch / name).write_text("x\n")
        verify = subprocess.run(
            [str(VERIFY), str(scratch)],
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )
        # The stub's reply has no verdict lines, so 3; its cost still reaches the ledger.
        self.assertEqual(verify.returncode, 3, verify.stdout + verify.stderr)
        self.assertEqual(self.ledger_lines()[-1]["who"], "verifier V1")
        (self.run_dir / "followup.md").write_text("Carry on.\n")
        self.assertEqual(self.launch(self.worktree, self.run_dir, "--resume")[0], 0)
        second = self.calls_made()[-1]["argv"]
        self.assertEqual(self.flag(second, "--max-budget-usd"), "8")

    def ledger_cli(self, *args):
        run = subprocess.run(
            [str(LEDGER), *args],
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )
        return run.returncode, run.stdout + run.stderr

    def test_each_call_is_capped_at_8_by_default(self):
        self.brief()
        for value in (None, ""):
            with self.subTest(value=value):
                self.ledger().unlink(missing_ok=True)
                self.calls.unlink(missing_ok=True)
                self.env.pop("IMPLEMENT_CALL_MAX_USD", None)
                if value is not None:
                    self.env["IMPLEMENT_CALL_MAX_USD"] = value
                self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
                (call,) = self.calls_made()
                self.assertEqual(self.flag(call["argv"], "--max-budget-usd"), "8")
        # Below the per-call cap, the cap less what's spent is the budget.
        self.env["IMPLEMENT_CALL_MAX_USD"] = "3"
        self.env["IMPLEMENT_MAX_USD"] = "10"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        self.assertEqual(
            self.flag(self.calls_made()[-1]["argv"], "--max-budget-usd"), "3"
        )

    def test_a_bad_per_call_cap_is_refused(self):
        self.brief()
        for cap in ("inf", "nan", "abc", "-1", "0", "1e3", "0.0", " 5", "5."):
            with self.subTest(cap=cap):
                self.env["IMPLEMENT_CALL_MAX_USD"] = cap
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 2, out)
                self.assertIn("IMPLEMENT_CALL_MAX_USD", out)
                self.assertNotIn("Traceback", out)
        self.assertEqual(self.calls_made(), [])

    def test_unsettled_calls_at_the_cap_are_named_with_settle(self):
        self.brief()
        start = {"who": "implementer", "call": 1, "event": "start", "budget": 20}
        for end in (
            None,
            {
                "who": "implementer",
                "call": 1,
                "event": "end",
                "usd": 20,
                "no_total": True,
            },
            {
                "who": "implementer",
                "call": 1,
                "event": "end",
                "usd": 20,
                "interrupted": True,
            },
        ):
            with self.subTest(end=end):
                self.ledger().unlink(missing_ok=True)
                self.plant(start, *([end] if end else []))
                code, out = self.launch(self.worktree, self.run_dir)
                self.assertEqual(code, 2, out)
                self.assertIn("ledger.py settle", out)
                self.assertIn("call 1", out)
                self.assertEqual(self.spent(), "20")
                self.assertEqual(
                    self.ledger_cli("settle", "proj--spec", "1", "0.4")[0], 0
                )
                self.assertEqual(self.spent(), "0.4")
        self.assertEqual(self.calls_made(), [])

    # The signal tests: the launcher in a process group of its own, as a background task's is.

    def start(self, *args):
        proc = subprocess.Popen(
            [str(SCRIPT), *map(str, args)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=self.env,
            start_new_session=True,
        )
        self.addCleanup(self.reap, proc)
        pid_file = Path(f"{self.calls}.pid")
        for _ in range(300):
            if pid_file.exists() and pid_file.read_text():
                return proc, int(pid_file.read_text())
            if proc.poll() is not None:
                self.fail(
                    f"the launcher exited {proc.returncode}: {proc.stdout.read()}"
                )
            time.sleep(0.05)
        self.fail("the stub never started")

    def reap(self, proc):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.communicate()

    def finish(self, proc):
        out, _ = proc.communicate(timeout=30)
        return proc.returncode, out

    def gone(self, pid):
        for _ in range(60):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.05)
        return False

    def signals(self):
        log = Path(f"{self.calls}.signals")
        return log.read_text().split() if log.exists() else []

    def interruptible(self):
        self.brief()
        self.env.pop("IMPLEMENT_CALL_MAX_USD")
        self.env["IMPLEMENT_INTERRUPT_WAIT"] = "1"
        self.env["STUB_WAIT"] = "30"

    def test_stopping_the_task_charges_the_budget(self):
        self.interruptible()
        proc, stub = self.start(self.worktree, self.run_dir)
        os.killpg(proc.pid, signal.SIGTERM)
        time.sleep(1.5)
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (
            ProcessLookupError,
            PermissionError,
        ):  # macOS: a group left only a zombie
            pass
        self.finish(proc)
        self.assertTrue(self.gone(stub))
        start, end = self.ledger_lines()
        self.assertEqual(start["budget"], 8)
        self.assertEqual(
            (end["event"], end["usd"], end.get("interrupted")), ("end", 8, True)
        )
        self.assertEqual(self.spent(), "8")
        # The next run starts with 12 of the 20 left.
        for var in ("STUB_WAIT", "IMPLEMENT_INTERRUPT_WAIT"):
            self.env.pop(var)
        self.env["IMPLEMENT_CALL_MAX_USD"] = "100"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        self.assertEqual(
            self.flag(self.calls_made()[-1]["argv"], "--max-budget-usd"), "12"
        )

    def test_an_interrupted_call_is_settled_from_its_result(self):
        self.interruptible()
        self.env["STUB_COST"] = "0.4"
        proc, stub = self.start(self.worktree, self.run_dir)
        os.kill(proc.pid, signal.SIGINT)
        code, out = self.finish(proc)
        self.assertEqual(code, 6, out)
        self.assertTrue(self.gone(stub))
        self.assertEqual(self.signals(), ["SIGINT"])
        _, end, settled = self.ledger_lines()
        self.assertEqual((end["usd"], end["interrupted"]), (8, True))
        self.assertEqual((settled["event"], settled["usd"]), ("settled", 0.4))
        self.assertEqual(self.spent(), "0.4")
        self.assertIn("charged $0.4, its cost from its result", out)
        self.assertFalse((self.run_dir / "reply.md").exists())

    def test_a_stub_that_ignores_int_gets_term_then_kill(self):
        self.interruptible()
        self.env["STUB_IGNORE_INT"] = "1"
        proc, stub = self.start(self.worktree, self.run_dir)
        os.kill(proc.pid, signal.SIGINT)
        code, out = self.finish(proc)
        self.assertEqual(code, 6, out)
        self.assertTrue(self.gone(stub))
        self.assertEqual(self.signals(), ["SIGINT", "SIGTERM"])
        self.assertEqual([l["event"] for l in self.ledger_lines()], ["start", "end"])
        self.assertEqual(self.spent(), "8")
        self.assertIn("charged its whole budget, $8", out)

    def test_an_interrupted_resumed_call_is_settled_its_own_share(self):
        self.brief()
        self.env["STUB_CUMULATIVE"] = "1"
        self.env["STUB_COST"] = "1"
        self.assertEqual(self.launch(self.worktree, self.run_dir)[0], 0)
        (self.run_dir / "followup.md").write_text("Carry on.\n")
        self.interruptible()
        self.env["STUB_COST"] = "0.4"
        proc, stub = self.start(self.worktree, self.run_dir, "--resume")
        os.kill(proc.pid, signal.SIGINT)
        code, out = self.finish(proc)
        self.assertEqual(code, 6, out)
        settled = self.ledger_lines()[-1]
        self.assertEqual(
            (settled["event"], settled["session"], settled["total"], settled["usd"]),
            ("settled", "sess-1", 1.4, 0.4),
        )
        self.assertEqual(self.spent(), "1.4")

    def test_a_ledger_changed_during_an_interrupted_call_exits_4(self):
        self.interruptible()
        self.env["STUB_EXEC"] = (
            "import pathlib\n"
            "p = pathlib.Path(os.environ['HOME'], '.cache/implement-ledger/proj--spec.jsonl')\n"
            "p.write_text(p.read_text() + p.read_text().splitlines()[-1] + '\\n')\n"
        )
        proc, stub = self.start(self.worktree, self.run_dir)
        os.kill(proc.pid, signal.SIGINT)
        code, out = self.finish(proc)
        self.assertEqual(code, 4, out)
        self.assertIn("implement-ledger", out)
        self.assertTrue(self.gone(stub))
        self.assertNotIn("end", [l.get("event") for l in self.ledger_lines()])
        self.assertNotIn("settled", [l.get("event") for l in self.ledger_lines()])

    def test_a_git_hook_written_during_an_interrupted_call_exits_4(self):
        self.interruptible()
        self.env["STUB_COST"] = "0.4"
        self.stub_does("(common / 'hooks' / 'post-commit').write_text('#!/bin/sh\\n')")
        proc, stub = self.start(self.worktree, self.run_dir)
        os.kill(proc.pid, signal.SIGINT)
        code, out = self.finish(proc)
        self.assertEqual(code, 4, out)
        self.assertIn("hooks/post-commit", out)
        self.assertEqual(self.spent(), "0.4")


if __name__ == "__main__":
    unittest.main()
