"""Tests that the user docs hold together: every link and section link in them goes somewhere, the
command reference names every mode a skill takes, and the containment page lists the websites the
sandbox allows.

Run with: python3 -m unittest discover -s ~/code/github.com/claude-skills/tests
"""

import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
# The living docs. Dated documents (docs/specs, records, the changelog) keep the links they had, and
# the example note is a run's own output.
PAGES = [
    REPO / "README.md",
    REPO / "CLAUDE.md",
    *sorted((REPO / "docs").glob("*.md")),
    REPO / "docs" / "examples" / "mind-map-index.md",
]
FENCE = re.compile(r"^ *```.*?^ *```", re.MULTILINE | re.DOTALL)
LINK = re.compile(r"\]\((?!https?:|mailto:)([^)\s]+)\)|(?:src|srcset)=\"([^\"]+)\"")
HEADING = re.compile(r"^#{1,6} +(.+?) *$", re.MULTILINE)


def anchors(text):
    """The section links GitHub makes for a page's headings."""
    found, seen = set(), {}
    for heading in HEADING.findall(FENCE.sub("", text)):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        found.add(f"{slug}-{n}" if n else slug)
    return found


def broken(page, text):
    """Each relative link on the page that names no file, or no section of the file it names."""
    out = []
    for match in LINK.finditer(re.sub(r"`[^`\n]*`", "", FENCE.sub("", text))):
        target = match.group(1) or match.group(2)
        path, _, anchor = target.partition("#")
        file = (page.parent / path).resolve() if path else page
        if not file.exists():
            out.append(target)
        elif anchor and anchor not in anchors(text if file == page else file.read_text()):
            out.append(target)
    return out


class Links(unittest.TestCase):
    def test_every_link_goes_somewhere(self):
        for page in PAGES:
            with self.subTest(page=page.relative_to(REPO).as_posix()):
                self.assertEqual(broken(page, page.read_text()), [])

    def test_a_broken_link_is_caught(self):
        page = REPO / "README.md"
        for text in ("[x](docs/no-such-page.md)", "[x](#no-such-section)", "[x](docs/costs.md#nope)"):
            with self.subTest(text):
                self.assertEqual(len(broken(page, text)), 1)
        self.assertEqual(broken(page, "# Set up `~/notes`\n\n[x](#set-up-notes)"), [])


class Commands(unittest.TestCase):
    def test_every_mode_is_in_the_reference(self):
        text = (REPO / "docs" / "commands.md").read_text()
        for skill in ("idea", "research", "spec", "cold-review", "implement"):
            hint = re.search(
                r"^argument-hint: *(.+)$",
                (REPO / "skills" / skill / "SKILL.md").read_text(),
                re.MULTILINE,
            ).group(1)
            # The bare words of the hint, outside <…> and "…", are the modes: quick, finish, done.
            bare = re.sub(r"<[^>]*>|\"[^\"]*\"|\[direction\]", " ", hint)
            for mode in ["", *sorted(set(re.findall(r"[a-z]+", bare)))]:
                with self.subTest(skill=skill, mode=mode):
                    self.assertIn(f"`/{skill} {mode}".rstrip(), text)


class Containment(unittest.TestCase):
    def test_every_allowed_website_is_listed(self):
        settings = json.loads((REPO / "hooks" / "agent-sandbox.json").read_text())
        text = (REPO / "docs" / "containment.md").read_text()
        section = text.split("## Allowed websites", 1)[1].split("\n## ", 1)[0]
        listed = set(re.findall(r"`([a-z0-9.-]+\.[a-z]+)`", section))
        self.assertEqual(listed, set(settings["sandbox"]["network"]["allowedDomains"]))


if __name__ == "__main__":
    unittest.main()
