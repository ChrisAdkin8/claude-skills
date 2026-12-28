"""Tests for notes-starter/, the files a new ~/notes starts from: they work with the checks as they
are, and the README's setup commands put them in place.

Run with: python3 -m unittest discover -s ~/code/github.com/claude-skills/tests
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STARTER = REPO / "notes-starter"
SCRIPTS = REPO / "skills" / "research" / "scripts"
FIXTURES = REPO / "tests" / "fixtures" / "notes"
FENCE = re.compile(r"^```[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)
TEMPLATE = {"quick": "research.md", "full": "research.md", "ideas": "research-ideas.md"}


def required():
    """check-note.py's REQUIRED headings, read from its source."""
    for node in ast.parse((SCRIPTS / "check-note.py").read_text()).body:
        if isinstance(node, ast.Assign) and node.targets[0].id == "REQUIRED":
            return ast.literal_eval(node.value)
    raise AssertionError("check-note.py has no REQUIRED")


class Starter(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home)
        self.notes = self.home / "notes"
        self.env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "PYTHONDONTWRITEBYTECODE": "1",
            **{f"GIT_{who}_{what}": "t@example.com" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")},
        }  # fmt: skip

    def copy(self):
        shutil.copytree(STARTER, self.notes)
        for kind in ("ideas", "research"):
            (self.notes / kind).mkdir()

    def run_script(self, name, *args):
        run = subprocess.run(
            [sys.executable, str(SCRIPTS / name), *map(str, args)],
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )
        return run.returncode, run.stdout + run.stderr

    def test_templates_have_every_required_heading(self):
        for depth, headings in required().items():
            lines = (STARTER / "templates" / TEMPLATE[depth]).read_text().splitlines()
            for heading in headings:
                with self.subTest(depth=depth, heading=heading):
                    self.assertIn(heading, lines)

    def test_standing_text_is_only_prompts(self):
        # check-note.py fails a note that keeps a template line over 20 characters, so each such
        # line must be a prompt to replace, not a sentence every note would keep.
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import mdcheck

        for name in set(TEMPLATE.values()):
            for line in mdcheck.template_prompts(STARTER / "templates" / name):
                with self.subTest(template=name, line=line):
                    self.assertIn("{{", line)

    def test_sound_notes_pass_with_the_starter_files(self):
        self.copy()
        (self.notes / "projects/mindshare/attention-evidence.md").touch()
        for name in ("verified-full.md", "ideas.md"):
            with self.subTest(name):
                shutil.copy(FIXTURES / name, self.notes / "research" / name)
                code, out = self.run_script("check-note.py", self.notes / "research" / name)
                self.assertEqual(code, 0, out)
                self.assertIn("RESULT: PASS", out)

    def test_a_filled_in_template_passes_and_an_unfilled_one_fails(self):
        self.copy()
        text = (STARTER / "templates" / "research.md").read_text()
        note = self.notes / "research" / "2026-12-28-x.md"
        note.write_text(text)
        code, out = self.run_script("check-note.py", note)
        self.assertEqual(code, 1, out)
        self.assertIn("{{placeholder}}", out)
        for old, new in [
            ("{{YYYY-MM-DD}}", "2026-12-28"),
            ("{{full}}", "full"),
            ("{{area/sub-area}}", "testing/notes"),
            ("{{https://…}}", "https://example.com"),
            ("{{Optional. The table repo-health.sh prints, for any open-source project you recommend.}}", "| Repo |\n|---|\n| a/b |"),
        ]:  # fmt: skip
            self.assertIn(old, text)
            text = text.replace(old, new)
        note.write_text(re.sub(r"\{\{[^}]*\}\}", "Filled in [1]", text))
        code, out = self.run_script("check-note.py", note)
        self.assertEqual(code, 0, out)

    def test_the_index_builds(self):
        self.copy()
        code, out = self.run_script("build-index.py", self.notes)
        self.assertEqual(code, 0, out)

    def test_the_topic_command_works_with_and_without_notes(self):
        self.copy()
        (command,) = FENCE.findall((STARTER / "CLAUDE.md").read_text())
        for expected in ("", "1 test-fixture"):
            for shell in filter(shutil.which, ("bash", "zsh")):
                with self.subTest(shell=shell, expected=expected):
                    run = subprocess.run(
                        [shell, "-c", command],
                        capture_output=True,
                        text=True,
                        env=self.env,
                        check=False,
                    )
                    self.assertEqual((run.stdout.strip(), run.stderr), (expected, ""))
            shutil.copy(FIXTURES / "verified-full.md", self.notes / "research")

    def test_the_readme_setup_commands_work_and_overwrite_nothing(self):
        plugins = self.home / ".claude" / "plugins"
        plugins.mkdir(parents=True)
        record = {"plugins": {"checked-plans@checked-plans": [{"installPath": str(REPO)}]}}
        (plugins / "installed_plugins.json").write_text(json.dumps(record))
        blocks = [
            b for b in FENCE.findall((REPO / "README.md").read_text()) if "notes-starter" in b
        ]
        self.assertEqual(len(blocks), 1)
        for shell in filter(shutil.which, ("bash", "zsh")):
            with self.subTest(shell):
                shutil.rmtree(self.notes, ignore_errors=True)
                (self.notes / "templates").mkdir(parents=True)
                mine = self.notes / "templates" / "idea.md"
                mine.write_text("mine\n")

                def setup():
                    subprocess.run(
                        [shell, "-c", blocks[0]],
                        capture_output=True,
                        env=self.env,
                        check=False,
                    )

                def git(*args):
                    return subprocess.run(
                        ["git", "-C", str(self.notes), *args],
                        capture_output=True,
                        text=True,
                        env=self.env,
                        check=True,
                    ).stdout

                setup()
                self.assertEqual(mine.read_text(), "mine\n")
                for file in STARTER.rglob("*"):
                    self.assertTrue((self.notes / file.relative_to(STARTER)).exists(), file)
                self.assertTrue((self.notes / "ideas").is_dir())
                self.assertEqual(git("status", "--porcelain"), "")
                setup()  # again, as Troubleshooting says is safe
                self.assertEqual(git("rev-list", "--count", "HEAD").strip(), "1")


if __name__ == "__main__":
    unittest.main()
