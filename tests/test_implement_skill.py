"""Tests for skills/implement/SKILL.md: every git command /implement runs itself, outside
git-read.py, turns off the file watcher and hooks, and still matches a rule in its allowed-tools.

A `core.fsmonitor` command or a `post-commit` hook planted in the shared git dir from a linked
worktree runs on the next `git status` or commit in the main checkout (spike S5,
docs/specs/spikes/2026-10-02-implementer-sandbox-results.md). git-read.py turns both off for
reads; docs/specs/2026-10-02-implement-git-safeguard.md has /implement do the same for the
commands that change things.

Run with: python3 -m unittest discover -s tests
"""

import fnmatch
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_skill_frontmatter import allowed_tools

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skills" / "implement" / "SKILL.md"
FLAGS = "-c core.fsmonitor=false -c core.hooksPath=/dev/null"
# A backquoted command that starts with `git -C`. git-read.py's start with its own path, so they
# never match.
GIT_COMMAND = re.compile(r"`(git -C [^`]*)`")
BASH_RULE = re.compile(r"Bash\(([^)]*)\)")


def body(path):
    """The skill's text after its frontmatter."""
    lines = path.read_text().splitlines()
    return "\n".join(lines[lines.index("---", 1) + 1 :])


def git_commands(path):
    return GIT_COMMAND.findall(body(path))


class GitCommandsInTheSteps(unittest.TestCase):
    def test_every_git_command_turns_off_the_watcher_and_hooks(self):
        commands = git_commands(SKILL)
        # Gate status, worktree add (new and resume), the first add and commit, the evidence
        # add, commit and status, and the tool rules' own line: at least these.
        self.assertGreaterEqual(len(commands), 8, commands)
        for command in commands:
            with self.subTest(command=command):
                self.assertRegex(
                    command,
                    r"^git -C \S+ " + re.escape(FLAGS) + " ",
                    "write it git -C <dir> " + FLAGS + " …",
                )

    def test_every_git_command_is_pre_approved(self):
        rules = BASH_RULE.findall(allowed_tools(SKILL))
        self.assertTrue(rules)
        for command in git_commands(SKILL):
            with self.subTest(command=command):
                self.assertTrue(
                    any(fnmatch.fnmatchcase(command, rule) for rule in rules),
                    f"no Bash(...) rule in allowed-tools matches it: {rules}",
                )

    def test_no_rule_approves_git_without_the_flags(self):
        # A bare `git commit` in the user's checkout would run with its hooks on, and the steps
        # give none: every git rule is a `git -C` one, which the steps fill with both flags.
        for rule in BASH_RULE.findall(allowed_tools(SKILL)):
            with self.subTest(rule=rule):
                self.assertFalse(
                    rule.startswith("git ") and not rule.startswith("git -C ")
                )

    def test_the_tool_rules_say_to_keep_both_flags(self):
        rules = body(SKILL).split("**Tool calls.**", 1)[1].split("\n## ", 1)[0]
        self.assertIn(FLAGS, rules)
        self.assertIn("revert", rules)


class InterruptsAndCosts(unittest.TestCase):
    def step(self, number):
        return body(SKILL).split(f"\n## {number}. ", 1)[1].split("\n## ", 1)[0]

    def test_step_4_handles_exit_6_without_reading_the_reply(self):
        exit_6 = re.search(r"^\s*- \*\*6\*\*:(.*)$", self.step(4), re.MULTILINE)
        self.assertIsNotNone(exit_6, "no exit 6 in step 4")
        self.assertIn("interrupted", exit_6[1])
        self.assertIn("nothing", exit_6[1])

    def test_step_6_reads_the_ledger_report(self):
        command = (
            "${CLAUDE_PLUGIN_ROOT}/skills/implement/scripts/ledger.py report <run name>"
        )
        self.assertIn(f"`{command}`", self.step(6))
        rules = BASH_RULE.findall(allowed_tools(SKILL))
        self.assertTrue(
            any(fnmatch.fnmatchcase(command, rule) for rule in rules), rules
        )


class Gate(unittest.TestCase):
    """The gate's checks, step 2, all come before step 3 makes the worktree."""

    def gate(self):
        return body(SKILL).split("\n## 2. Gate\n", 1)[1].split("\n## ", 1)[0]

    def check(self, number):
        found = re.search(rf"^{number}\. (.*)$", self.gate(), re.MULTILINE)
        self.assertIsNotNone(found, f"no check {number} in the gate")
        return found[1]

    def test_check_5_runs_the_launchers_refusals_before_the_worktree(self):
        command = "${CLAUDE_PLUGIN_ROOT}/skills/implement/scripts/run-implementer.sh --check <run dir>"
        check = self.check(5)
        self.assertIn(f"`{command}`", check)
        text = body(SKILL)
        step_3 = text.index("\n## 3. Worktree\n")
        self.assertLess(text.index(command), text.index("worktree add", step_3))
        rules = BASH_RULE.findall(allowed_tools(SKILL))
        self.assertTrue(
            any(fnmatch.fnmatchcase(command, rule) for rule in rules), rules
        )

    def test_check_6_stops_on_a_hand_edit_after_the_review(self):
        command = "${CLAUDE_PLUGIN_ROOT}/skills/cold-review/scripts/review-state.py --plan <spec>"
        check = self.check(6)
        self.assertIn(f"`{command}`", check)
        rules = BASH_RULE.findall(allowed_tools(SKILL))
        self.assertTrue(
            any(fnmatch.fnmatchcase(command, rule) for rule in rules), rules
        )
        # Its action for each state review-state.py prints.
        for state in ("full", "unchanged", "done", "delta", "unlogged", "no-base"):
            with self.subTest(state=state):
                self.assertIn(f"`{state}`", check)
        self.assertRegex(check, r"`unlogged`[^`]*[Ss]top[^\n]*/cold-review <spec>")
        self.assertRegex(check, r"`no-base`[^`]*[Ss]top[^\n]*git fetch --unshallow")
        carry_on = check.split("`unlogged`", 1)[0]
        for state in ("full", "unchanged", "done", "delta"):
            with self.subTest(carries_on=state):
                self.assertIn(f"`{state}`", carry_on)

    def test_check_7_flags_dependencies_before_any_spend(self):
        # Neither sandbox has a network, so a repo whose checks need downloaded dependencies is
        # flagged at the gate, before the implementer is launched, with a pause to install them.
        check = self.check(7)
        for manifest in (
            "package.json", "pyproject.toml", "requirements*.txt", "uv.lock", "poetry.lock",
            "Pipfile", "Cargo.toml", "go.mod", "Gemfile", "pom.xml", "build.gradle*",
            "composer.json",
        ):  # fmt: skip
            with self.subTest(manifest=manifest):
                self.assertIn(f"`{manifest}`", check)
        # One question, the install option first and recommended, then carry on, then stop.
        self.assertRegex(
            check, r"[Ii]nstall[^\n]*\(recommended\)[^\n]*carry on[^\n]*stop"
        )
        text = body(SKILL)
        step_3 = text.split("\n## 3. Worktree\n", 1)[1].split("\n## ", 1)[0]
        # The pause: step 3 makes the worktree, prints its path and the install command, and
        # ends the turn before step 4 launches anything.
        pause = re.search(r"^- \*\*Dependencies:\*\*(.*)$", step_3, re.MULTILINE)
        self.assertIsNotNone(pause, "no Dependencies pause in step 3")
        for words in ("check 7", "<worktree>", "install command", "end your turn"):
            with self.subTest(pause=words):
                self.assertIn(words, pause[1])
        self.assertLess(
            text.index("\n7. **Dependencies.**"),
            text.index("\n## 4. The implementer\n"),
        )


class Names(unittest.TestCase):
    """Names built from the repo folder and the spec's basename go through hooks/run-name.py, so
    `Design Notes.md` or a folder called `My App` get a worktree, branch, run dir and scratch
    folder git and the launchers accept. The spec's and record's paths keep the real name."""

    RUN_NAME = "${CLAUDE_PLUGIN_ROOT}/hooks/run-name.py"

    def frame(self):
        return body(SKILL).split("\n## 1. Frame\n", 1)[1].split("\n## ", 1)[0]

    def test_the_frame_builds_names_from_run_names_output(self):
        frame = self.frame()
        for command in (f"{self.RUN_NAME} <repo dir>", f"{self.RUN_NAME} <basename>"):
            with self.subTest(command=command):
                self.assertIn(f"`{command}`", frame)
                rules = BASH_RULE.findall(allowed_tools(SKILL))
                self.assertTrue(
                    any(fnmatch.fnmatchcase(command, rule) for rule in rules), rules
                )
        for name, built in (
            ("<worktree>", "<repo>/../<safe repo>-worktrees/<safe basename>"),
            ("<branch>", "implement/<safe basename>"),
            ("<run name>", "<safe repo>--<safe basename>"),
            (
                "<scratch V<n>>",
                "~/.cache/implement-verify/<safe repo>/<safe basename>/V<n>",
            ),
            ("<record>", "<spec dir>/records/<basename>-record.md"),
        ):
            with self.subTest(name=name):
                self.assertIn(f"`{name}`: `{built}`", frame)
        # Nothing else in the skill builds a name from the raw ones.
        self.assertNotIn("<repo dir>--<basename>", body(SKILL))
        self.assertNotIn("implement/<basename>", body(SKILL))

    def test_no_branch_is_built_from_the_raw_basename(self):
        for path in (
            REPO / "skills" / "spec" / "SKILL.md",  # the hand-off
            REPO / "skills" / "spec" / "done-step.md",  # /spec done's lookup
            REPO / "hooks" / "agents" / "implementer.md",  # its clean-up
        ):
            with self.subTest(path=path.name):
                self.assertNotIn("implement/<spec basename>", path.read_text())
        self.assertIn(
            "run-name.py", (REPO / "skills" / "spec" / "SKILL.md").read_text()
        )
        self.assertIn(
            "run-name.py", (REPO / "skills" / "spec" / "done-step.md").read_text()
        )
        implementer = (REPO / "hooks" / "agents" / "implementer.md").read_text()
        self.assertRegex(
            implementer, r"medium --fix <branch>`[^\n]*git branch --show-current"
        )


FENCE = re.compile(r"(?ms)^\s*```\n(.*?)^\s*```")
DONE_STEP = REPO / "skills" / "spec" / "done-step.md"


class Closing(unittest.TestCase):
    """The report ends with the commands to review, merge and clean up, printed from a fenced
    block: inline `git -C` commands would be read as the skill's own, which need both -c flags
    and an allowed-tools rule. /spec done repeats the merge and clean-up, building the names
    itself."""

    def step(self, heading):
        return body(SKILL).split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]

    def assert_in_order(self, text, parts):
        at = -1
        for part in parts:
            with self.subTest(part=part):
                self.assertIn(part, text[at + 1 :])
                at = text.index(part, at + 1)

    def test_step_6_ends_with_the_closing_commands_in_a_fenced_block(self):
        step = self.step("6. Evidence and report")
        blocks = FENCE.findall(step)
        self.assertTrue(blocks, "no fenced block in step 6")
        block = blocks[-1]
        self.assertNotIn("`", block)
        self.assert_in_order(
            block,
            [
                "git -C <repo> log --oneline <Started at>..<branch>",
                "git -C <repo> diff <Started at>...<branch>",
                "/spec done <absolute path of the spec in the worktree>",
                "merge --no-ff <branch>",
                "git -C <repo> worktree remove <worktree>",
                "git -C <repo> branch -d <branch>",
                "~/.cache/implement-runs/<run name>",
                "~/.cache/implement-verify/<safe repo>/<safe basename>",
            ],
        )
        self.assertNotIn("implement-ledger", block)

    def test_resume_prunes_a_registered_but_missing_worktree_and_retries(self):
        command = f"git -C <repo> {FLAGS} worktree prune"
        resume = re.search(
            r"^- \*\*Resume:\*\*(.*)$", self.step("3. Worktree"), re.MULTILINE
        )
        self.assertIsNotNone(resume)
        self.assertIn(f"`{command}`", resume[1])
        self.assertIn("registered", resume[1])
        rules = BASH_RULE.findall(allowed_tools(SKILL))
        self.assertTrue(
            any(fnmatch.fnmatchcase(command, rule) for rule in rules), rules
        )

    def test_done_step_builds_the_names_and_prints_the_commands(self):
        text = DONE_STEP.read_text()
        report = text.split("**Report**", 1)[1]
        git_read = "${CLAUDE_PLUGIN_ROOT}/hooks/git-read.py"
        run_name = "${CLAUDE_PLUGIN_ROOT}/hooks/run-name.py"
        for command in (
            f"{git_read} -C <spec dir> rev-parse --show-toplevel",
            f"{git_read} -C <worktree> worktree list",
            f"{run_name} '<repo dir>'",
            f"{run_name} '<spec basename>'",
        ):
            with self.subTest(command=command):
                self.assertIn(f"`{command}`", report)
        # The main checkout is the first line of worktree list, and the commands come only when
        # the spec isn't in it.
        self.assertRegex(
            report, r"first line[^\n]*worktree list|worktree list[^\n]*first line"
        )
        self.assertRegex(report, r"isn't the main checkout")
        blocks = FENCE.findall(report)
        self.assertTrue(blocks, "no fenced block in done-step's report")
        self.assert_in_order(
            blocks[-1],
            [
                "merge --no-ff <branch>",
                "git -C <repo> worktree remove <worktree>",
                "git -C <repo> branch -d <branch>",
                "~/.cache/implement-runs/<run name>",
                "~/.cache/implement-verify/<safe repo>/<safe basename>",
            ],
        )


class Copies(unittest.TestCase):
    """The verifier's scratch copy is deleted once its reply is in the record, and the spike's
    once folded, by commands each skill pre-approves."""

    def test_step_5_exports_before_only_where_needed_and_cleans_up(self):
        step = body(SKILL).split("\n## 5. Verify\n", 1)[1].split("\n## ", 1)[0]
        prepare = "${CLAUDE_PLUGIN_ROOT}/skills/implement/scripts/prepare-verify.sh"
        self.assertIn(
            f"`{prepare} <scratch V1> <worktree> <Started at> <the branch's HEAD> --before <Wn>[,<Wn>…]`",
            step,
        )
        clean = f"{prepare} --clean <scratch V1>"
        self.assertIn(f"`{clean}`", step)
        self.assertLess(step.index("**Copy its reply**"), step.index(clean))
        # <scratch V<n>> as the Frame builds it.
        command = clean.replace("<scratch V1>", "~/.cache/implement-verify/r/s/V1")
        rules = BASH_RULE.findall(allowed_tools(SKILL))
        self.assertTrue(any(fnmatch.fnmatchcase(command, rule) for rule in rules), rules)

    def test_spike_step_cleans_up_with_a_pre_approved_command(self):
        spec_skill = REPO / "skills" / "spec" / "SKILL.md"
        steps = (REPO / "skills" / "spec" / "spike-step.md").read_text()
        report = steps.split("## 7e. Report", 1)[1]
        clean = "${CLAUDE_PLUGIN_ROOT}/skills/spec/scripts/prepare-spike.sh --clean <scratch>"
        self.assertIn(f"`{clean}`", report)
        command = clean.replace("<scratch>", "~/.cache/spec-spikes/r/s/S1")
        rules = BASH_RULE.findall(allowed_tools(spec_skill))
        self.assertTrue(any(fnmatch.fnmatchcase(command, rule) for rule in rules), rules)

    def test_verifier_marks_a_row_with_no_before_cannot_run_as_a_whole(self):
        verifier = (REPO / "skills" / "implement" / "verifier.md").read_text()
        rule_7 = re.search(r"^7\. (.*)$", verifier, re.MULTILINE)[1]
        self.assertIn("CANNOT-RUN as a whole", rule_7)
        # The reply's rule agrees: a missing before/W<n>/ isn't judged on the other half.
        reply_rule = re.search(r"^- \*\*Result\*\*(.*)$", verifier, re.MULTILINE)[1]
        self.assertRegex(reply_rule, r"`before/W<n>/` is missing, the whole row is CANNOT-RUN")


class ExitCodes(unittest.TestCase):
    def step(self, heading):
        return body(SKILL).split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]

    def test_steps_4_and_5_stop_on_exit_5_and_relay_the_guidance(self):
        # Both launchers exit 5 when the run found no Claude account (hooks/launch-checks.sh). A
        # follow-up would go to a session with no account, so the skill stops and relays it.
        for heading in ("4. The implementer", "5. Verify"):
            with self.subTest(step=heading):
                step = self.step(heading)
                self.assertRegex(step, r"\*\*5\*\*[^\n]*account")
                self.assertRegex(step, r"\*\*5\*\*[^\n]*[Ss]top")


class PlantedWatcherAndHook(unittest.TestCase):
    """A scratch repo's git dir gets a core.fsmonitor command and a post-commit hook, each
    writing a marker. status, add and commit, run with the flags as SKILL.md writes them, leave
    no marker; run without them, as a control, they leave both."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.env = {
            **os.environ,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("commit", "-q", "--allow-empty", "-m", "first")
        self.fsmonitor_marker = self.tmp / "fsmonitor-ran"
        self.hook_marker = self.tmp / "post-commit-ran"
        watcher = self.tmp / "watcher"
        watcher.write_text(
            f"#!/bin/sh\ntouch {shlex.quote(str(self.fsmonitor_marker))}\nexit 1\n"
        )
        watcher.chmod(0o755)
        self.git("config", "core.fsmonitor", str(watcher))
        hook = self.repo / ".git" / "hooks" / "post-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\ntouch {shlex.quote(str(self.hook_marker))}\n")
        hook.chmod(0o755)

    def git(self, *args, flags=()):
        return subprocess.run(
            ["git", "-C", str(self.repo), *flags, *args],
            capture_output=True,
            text=True,
            check=True,
            env=self.env,
            timeout=60,
        ).stdout

    def status_add_commit(self, flags):
        (self.repo / "a.txt").write_text("a\n")
        self.git("status", "--porcelain", flags=flags)
        self.git("add", "a.txt", flags=flags)
        self.git("commit", "-q", "-m", "change", flags=flags)

    def test_with_the_flags_nothing_planted_runs(self):
        self.status_add_commit(FLAGS.split())
        self.assertFalse(self.fsmonitor_marker.exists(), "core.fsmonitor ran")
        self.assertFalse(self.hook_marker.exists(), "the post-commit hook ran")
        self.assertIn("change", self.git("log", "--oneline", flags=FLAGS.split()))

    def test_without_the_flags_both_run(self):
        # The control: the plant works, so the test above can see a missing flag.
        self.status_add_commit(())
        self.assertTrue(self.fsmonitor_marker.exists(), "core.fsmonitor didn't run")
        self.assertTrue(self.hook_marker.exists(), "the post-commit hook didn't run")


if __name__ == "__main__":
    unittest.main()
