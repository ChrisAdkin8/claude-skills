"""Tests for skills/research/scripts/check-note.py: its structure, topic, Verification, word-limit
and ideas-depth checks.

Run with: python3 -m unittest discover -s ~/code/github.com/claude-skills/tests
"""

import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "skills" / "research" / "scripts" / "check-note.py"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "notes" / "verified-full.md"
IDEAS = Path(__file__).resolve().parent / "fixtures" / "notes" / "ideas.md"
HEADER = "Checked on 2026-09-15 by research-verifier: 1 of 2 claims confirmed."


def check(text, *flags, siblings=None):
    """(output, result line) from check-note.py on a note with this text, alone in its folder
    unless siblings maps other filenames to their text."""
    with tempfile.TemporaryDirectory() as tmp:
        note = Path(tmp) / "note.md"
        note.write_text(text)
        for name, sibling in (siblings or {}).items():
            (Path(tmp) / name).write_text(sibling)
        run = subprocess.run(
            [sys.executable, str(CHECKER), *flags, str(note)],
            capture_output=True,
            text=True,
            check=False,  # exit 1 is a verdict
        )
    return run.stdout, run.stdout.strip().splitlines()[-1]


def words_above_sources(output):
    return int(re.search(r"(\d+) words above Sources", output).group(1))


def padded(text, extra_words):
    """The note with a Findings paragraph of extra_words words added."""
    pad = " ".join(["filler"] * extra_words)
    return text.replace("### Counter-evidence", f"{pad}\n\n### Counter-evidence", 1)


class Baseline(unittest.TestCase):
    def test_fixture_passes(self):
        out, result = check(FIXTURE.read_text())
        self.assertEqual(result, "RESULT: PASS", out)

    def test_directory_fails_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = subprocess.run(
                [sys.executable, str(CHECKER), tmp],
                capture_output=True, text=True, check=False,
            )  # fmt: skip
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.stdout.strip().splitlines()[-1], "RESULT: FAIL")


class HeaderAgainstTable(unittest.TestCase):
    def test_mismatch_fails_a_final_note(self):
        text = FIXTURE.read_text().replace(HEADER, HEADER.replace("1 of 2", "2 of 3"))
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertRegex(out, r"FAIL: .*header says 2 of 3")

    def test_mismatch_warns_on_a_draft(self):
        text = FIXTURE.read_text().replace(HEADER, HEADER.replace("1 of 2", "2 of 3"))
        text = text.replace("status: final", "status: draft")
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertRegex(out, r"WARN: .*header says 2 of 3")

    def test_header_without_counts_warns(self):
        text = FIXTURE.read_text().replace(
            HEADER, "Checked on 2026-09-15 by research-verifier."
        )
        out, _ = check(text)
        self.assertRegex(out, r"WARN: .*doesn't say 'N of M")


class SampleStated(unittest.TestCase):
    """The verifier checks a sample; the 'Checked on' line says how big a share."""

    def test_sample_unstated_warns(self):
        out, result = check(FIXTURE.read_text())
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertIn("a sample of the note's 3 cited claims", out)

    def test_sample_stated_is_quiet(self):
        header = HEADER.replace(
            "confirmed.", "confirmed, a sample of the note's 3 cited claims."
        )
        out, _ = check(FIXTURE.read_text().replace(HEADER, header))
        self.assertNotIn("cited in the note", out)

    def test_wrong_size_warns(self):
        header = HEADER.replace(
            "confirmed.", "confirmed, a sample of the note's 9 cited claims."
        )
        out, _ = check(FIXTURE.read_text().replace(HEADER, header))
        self.assertIn("about 3 cited in the note", out)

    def test_counting(self):
        spec = importlib.util.spec_from_file_location("check_note", CHECKER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        prose = [
            "## Findings",
            "",
            "One is cited [1]. Two is not. Three is [2][3], and so on.",
            "- A bullet cites [4].",
            "- A bullet does not.",
            "",
            "| Repo | Stars |",
            "|---|---|",
            "| a/b | 10 [5] |",
            "| c/d | 20 |",
            "",
            "Code like `x[1]` isn't a citation.",
        ]
        self.assertEqual(module.cited_claims(prose), 4)


class HeadingRule(unittest.TestCase):
    """heading_index matches a heading as mdcheck.section does: whole, not as a prefix."""

    def test_heading_index_skips_a_longer_heading(self):
        spec = importlib.util.spec_from_file_location("check_note", CHECKER)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        lines = ["## Sources and notes", "x", "## sources", "1. A source."]
        self.assertEqual(module.heading_index(lines, "## Sources"), 2)


class LimitAfterVerification(unittest.TestCase):
    def setUp(self):
        self.base = FIXTURE.read_text()
        self.words = words_above_sources(check(self.base)[0])

    def over(self, fraction, text=None):
        extra = int(1500 * (1 + fraction)) - self.words
        return padded(text or self.base, extra)

    def test_five_percent_over_warns(self):
        out, result = check(self.over(0.05))
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertRegex(out, r"WARN: .*over the 1500 limit after verification")

    def test_fifteen_percent_over_fails(self):
        out, result = check(self.over(0.15))
        self.assertEqual(result, "RESULT: FAIL", out)

    def test_unverified_note_over_fails(self):
        text = self.base.split("## Verification")[0].replace(
            "status: final", "status: draft"
        )
        out, result = check(self.over(0.05, text))
        self.assertEqual(result, "RESULT: FAIL", out)

    def test_headroom_budget_has_no_tolerance(self):
        extra = int(1300 * 1.05) - self.words
        out, result = check(padded(self.base, extra), "--headroom")
        self.assertEqual(result, "RESULT: FAIL", out)


class Placeholders(unittest.TestCase):
    def test_expression_in_inline_code_passes(self):
        text = padded(FIXTURE.read_text(), 0).replace(
            "### Counter-evidence",
            "Helm renders `{{ .Values.image }}` at install time.\n\n### Counter-evidence",
            1,
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_placeholder_in_prose_fails(self):
        text = FIXTURE.read_text().replace(
            "### Counter-evidence", "Owned by {{owner}}.\n\n### Counter-evidence", 1
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("{{placeholder}}", out)

    def test_stray_backtick_neither_hides_nor_invents_a_placeholder(self):
        # Inline code ends at its line: a lone backtick mustn't pair with one lines later.
        for extra, verdict in (
            ("It costs 5` more.\n\nOwned by {{owner}}, see `x`.", "RESULT: FAIL"),
            ("It costs 5` more.\n\nHelm renders `{{ .Values.x }}`.", "RESULT: PASS"),
        ):
            with self.subTest(extra=extra):
                text = FIXTURE.read_text().replace(
                    "### Counter-evidence", f"{extra}\n\n### Counter-evidence", 1
                )
                out, result = check(text)
                self.assertEqual(result, verdict, out)


class PoolRowsAreNotStale(unittest.TestCase):
    """A Verification row may quote a Candidate pool line, which sits after Sources."""

    def test_row_quoting_pool_line(self):
        spec = importlib.util.spec_from_file_location("check_note", CHECKER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        body = [
            "## Bottom line",
            "",
            "Build the thing [1].",
            "",
            "## Sources",
            "",
            "1. [Thing](https://example.com): the thing.",
            "",
            "## Candidate pool",
            "",
            "- [tool] **Gizmo**: nobody has built a gizmo. Cut: too small.",
            "",
            "## Verification",
            "",
            "Checked on 2026-09-15 by research-verifier: 1 of 1 claims confirmed.",
            "",
            "| Claim | Cited | Verdict | Resolution |",
            "|---|---|---|---|",
            "| nobody has built a gizmo | [1] | CONFIRMED | |",
        ]
        prose, pool = body[:4], body[9:11]
        fails, warns = [], []
        module.check_verification(body, prose, "final", fails, warns, pool)
        self.assertFalse(
            [p for p in fails + warns if "no longer appears" in p], fails + warns
        )


class BudgetEscapes(unittest.TestCase):
    """Text the word budget and the other checks used to miss."""

    def test_indented_prose_after_a_blank_line_is_not_a_source(self):
        pad = "    " + " ".join(["filler"] * 2000)
        text = FIXTURE.read_text().replace(
            "2. [Gadget spec](https://example.com/gadgets): boxes of 12.\n",
            "2. [Gadget spec](https://example.com/gadgets): boxes of 12.\n\n"
            + pad
            + "\n",
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("lines of prose after Sources", out)

    def test_wrapped_source_is_still_a_source(self):
        text = FIXTURE.read_text().replace(
            "2. [Gadget spec](https://example.com/gadgets): boxes of 12.\n",
            "2. [Gadget spec](https://example.com/gadgets):\n   boxes of 12.\n",
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_unclosed_code_block_fails(self):
        text = FIXTURE.read_text().replace(
            "Run the tests.", "Run the tests.\n\n```bash\nmake test"
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("is never closed", out)

    def test_byte_order_mark_before_frontmatter(self):
        out, result = check("\ufeff" + FIXTURE.read_text())
        self.assertEqual(result, "RESULT: PASS", out)


class IdeasDepth(unittest.TestCase):
    """depth: ideas, which only the paid research-ideas eval exercised before: the Candidate pool
    and the Shortlist rubric."""

    def setUp(self):
        self.text = IDEAS.read_text()

    def fails_with(self, text, reason):
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn(reason, out)

    def test_fixture_passes(self):
        out, result = check(self.text)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_too_few_candidates(self):
        pool = self.text.split("## Candidate pool\n", 1)[1]
        kept = "\n".join(pool.strip().splitlines()[:10])
        self.fails_with(
            self.text.replace(pool, "\n" + kept + "\n"), "at least 20 are required"
        )

    def test_untagged_and_unmarked_candidates(self):
        self.fails_with(
            self.text.replace("- [tool] Candidate 2,", "- Candidate 2,"),
            "have no [lens] tag",
        )
        self.fails_with(
            self.text.replace(
                "Candidate 2, a widget tool idea. Cut: overlaps a stronger candidate.",
                "Candidate 2, a widget tool idea.",
            ),
            "marked neither 'Cut: <reason>' nor 'Shortlisted #n'",
        )

    def test_lens_outside_scope(self):
        self.fails_with(
            self.text.replace("- [tool] Candidate 2,", "- [game] Candidate 2,"),
            "lenses outside this note's scope: game",
        )

    def test_prose_in_the_pool_fails_indented_or_not(self):
        for indent in ("", "    "):
            with self.subTest(indent=repr(indent)):
                prose = "\n".join(f"{indent}More thoughts, line {k}." for k in range(3))
                self.fails_with(
                    self.text + "\n" + prose + "\n",
                    "lines of prose in the Candidate pool",
                )

    def test_very_long_candidate_fails(self):
        long = " ".join(["word"] * 130)
        self.fails_with(
            self.text.replace(
                "Candidate 2, a widget", f"Candidate 2, {long}, a widget"
            ),
            "candidates run over 120 words",
        )

    def test_shortlist_rubric(self):
        self.fails_with(
            self.text.replace("| Why it flops |", "| Risk |"),
            "missing rubric columns: Why it flops",
        )
        self.fails_with(
            self.text.replace("| Baseline | Do nothing", "| 6 | Do nothing"),
            "no baseline row",
        )
        self.fails_with(
            self.text.replace("| a gif | a week |", "|  | a week |", 1),
            "rows with empty cells",
        )
        rows = [l for l in self.text.splitlines() if l.startswith(("| 4 |", "| 5 |"))]
        self.fails_with(
            "\n".join(l for l in self.text.splitlines() if l not in rows),
            "5 to 7 are required",
        )

    def test_pool_before_sources_fails(self):
        head, pool = self.text.split("## Candidate pool\n", 1)
        moved = head.replace(
            "## Sources", "## Candidate pool\n" + pool + "\n## Sources"
        )
        out, result = check(moved)
        self.assertEqual(result, "RESULT: FAIL", out)


if __name__ == "__main__":
    unittest.main()


class StaleRows(unittest.TestCase):
    """A Verification row vouches for a claim only while the note still says it, word for word."""

    def test_edited_number_is_stale(self):
        # "boxes of 12" still appears inside "boxes of 120"; the row must not vouch for it.
        text = FIXTURE.read_text().replace("boxes of 12 [2]", "boxes of 120 [2]")
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("no longer appears in the note", out)

    def test_row_quoting_the_whole_sentence_matches(self):
        # The note reads "each [1]."; a row that quotes "each." is the same claim.
        text = FIXTURE.read_text().replace(
            "| Widgets weigh 3 kg each | [1]", "| Widgets weigh 3 kg each. | [1]"
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_claim_split_across_paragraphs_is_stale(self):
        text = (
            FIXTURE.read_text()
            .replace(
                "Widgets weigh 3 kg each [1]. Gadgets ship in boxes of 12 [2].",
                "Widgets weigh 3 kg each [1]. Gadgets ship in boxes\n\nof 12 [2].",
            )
            .replace(" and gadgets ship in boxes of 12 [2]", "")
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("no longer appears in the note", out)


class UnverifiedMarks(unittest.TestCase):
    """A row resolved as marked (unverified) needs the mark in the claim's own sentence."""

    def setUp(self):
        self.text = (
            FIXTURE.read_text()
            .replace("1 of 2 claims confirmed", "0 of 2 claims confirmed")
            .replace(
                "| Widgets weigh 3 kg each | [1] | CONFIRMED | |",
                "| Widgets weigh 3 kg each | [1] | UNREACHABLE | marked *(unverified)* |",
            )
        )

    def test_mark_in_the_claims_sentence_passes(self):
        text = self.text.replace("3 kg each [1]", "3 kg each [1] *(unverified)*")
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_mark_after_the_full_stop_passes(self):
        text = self.text.replace(
            "3 kg each [1].", "3 kg each [1]. *(unverified)*"
        ).replace("3 kg each [1],", "3 kg each [1] *(unverified)*,")
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_mark_on_another_sentence_fails(self):
        text = self.text.replace(
            "boxes of 12 [2].", "boxes of 12 [2] *(unverified)*."
        ).replace("3 kg each [1],", "3 kg each [1] *(unverified)*,")
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("isn't marked *(unverified)*", out)

    def test_mark_after_the_previous_sentence_is_not_this_ones(self):
        # The mark follows the Widgets sentence's full stop, so it's that sentence's, not the
        # Gadgets claim's that comes next.
        text = (
            FIXTURE.read_text()
            .replace(
                "| Gadgets ship in boxes of 12 | [2] | WRONG | corrected from boxes of 10, cited [2] |",
                "| Gadgets ship in boxes of 12 | [2] | UNREACHABLE | marked *(unverified)* |",
            )
            .replace(
                "boxes of 12 [2]. Confidence",
                "boxes of 12 [2] *(unverified)*. Confidence",
            )
            .replace("3 kg each [1]. Gadgets", "3 kg each [1]. *(unverified)* Gadgets")
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("isn't marked *(unverified)*", out)


class Traceable(unittest.TestCase):
    """Every source must be one a reader can go back to."""

    SPEC = "[Gadget spec](https://example.com/gadgets): boxes of 12."

    def result(self, source, *flags):
        text = FIXTURE.read_text()
        self.assertIn(self.SPEC, text)
        return check(text.replace(self.SPEC, source), *flags)

    def test_untraceable_source(self):
        out, result = self.result("A blog post I read: boxes of 12.")
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertRegex(out, r"WARN: sources a reader can't go back to: 2\.")
        out, result = self.result("A blog post I read: boxes of 12.", "--headroom")
        self.assertEqual(result, "RESULT: FAIL", out)

    def test_traceable_sources_are_quiet(self):
        for source in (
            self.SPEC,
            "`gh api repos/o/r --jq .stargazers_count`: 12.",
            "Price List API, GET https://pricing.example.com/x: 12.",
            '[Attention evidence](../projects/mindshare/attention-evidence.md): boxes of 12.',
            "The runbook, ~/code/app/README: boxes of 12.",
            'Web searches on 2026-09-15 for "gadget boxes": nothing found.',
            "Gadget spec, boxes of 12:\n   https://example.com/gadgets",
        ):
            with self.subTest(source):
                out, _ = self.result(source, "--headroom")
                self.assertNotIn("go back to", out)


class LooseFigures(unittest.TestCase):
    """A figure in the Bottom line or Recommendation needs a cited claim behind it."""

    def output(self, sentence, heading="## Bottom line\n\n", finding=""):
        text = FIXTURE.read_text().replace(heading, heading + sentence + " ", 1)
        return check(text.replace("### Counter", finding + "### Counter", 1))[0]

    def test_uncited_figures_warn(self):
        for sentence, figure in [
            ("It costs $20 a month.", "20"),
            ("Some 4,000 firms use it.", "4000"),
            ("Version 3.2 is current.", "3.2"),
            ("It saves 5 % of the bill.", "5"),
        ]:
            with self.subTest(sentence):
                self.assertRegex(
                    self.output(sentence), rf"WARN: figures in the Bottom line .*: {figure}\."
                )

    def test_recommendation_is_read_too(self):
        out = self.output("Budget $75.", "## Recommendation\n\n")
        self.assertRegex(out, r"WARN: figures in the Bottom line .*: 75\.")

    def test_backed_marked_and_small_figures_are_quiet(self):
        for sentence, finding in [
            ("It costs $20 a month [1].", ""),
            ("It costs $20 a month.", "The plan is $20 a month [1].\n\n"),
            ("It costs $20 a month *(inferred)*.", ""),
            ("Of the 3 options, qwen3.5:9b released on 10 August 2026 wins.", ""),
            ("It shipped on 2026-08-10 on a t3.large.", ""),
        ]:
            with self.subTest(sentence):
                self.assertNotIn("figures in the", self.output(sentence, finding=finding))


class Evidence(unittest.TestCase):
    """The Verification table's optional Evidence column."""

    def with_evidence(self, quote):
        text = FIXTURE.read_text()
        for old, new in [
            ("| Verdict | Resolution |\n|---|", "| Verdict | Resolution | Evidence |\n|---|---|"),
            ("| [1] | CONFIRMED | |", f"| [1] | CONFIRMED | | {quote} |"),
            ("boxes of 10, cited [2] |", 'boxes of 10, cited [2] | "boxes of 12" |'),
        ]:
            self.assertIn(old, text)
            text = text.replace(old, new)
        return check(text)

    def test_a_note_without_the_column_is_quiet(self):
        self.assertNotIn("Evidence", check(FIXTURE.read_text())[0])

    def test_filled_is_quiet(self):
        out, result = self.with_evidence('"3 kg \\| each"')
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertNotIn("Evidence", out)

    def test_blank_confirmed_row_warns(self):
        out, result = self.with_evidence("")
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertRegex(out, r"WARN: CONFIRMED .* no Evidence .*'Widgets weigh 3 kg each'")


class Markdown(unittest.TestCase):
    """Fences, tables, frontmatter lists and account IDs, read the way markdown and YAML do."""

    def test_tilde_fence_is_code(self):
        block = "~~~\n" + " ".join(["word"] * 300) + " [9]\n~~~\n\n"
        base, _ = check(FIXTURE.read_text())
        out, result = check(
            FIXTURE.read_text().replace(
                "### Counter-evidence", block + "### Counter-evidence"
            )
        )
        self.assertEqual(
            result, "RESULT: PASS", out
        )  # [9] inside the fence isn't a citation
        self.assertEqual(words_above_sources(out), words_above_sources(base))

    def test_table_pipes_are_not_words(self):
        base, _ = check(FIXTURE.read_text())
        row = "| a | b | c | d | e | f | g | h |\n"
        out, _ = check(FIXTURE.read_text().replace("| Summary |", row + "| Summary |"))
        self.assertEqual(words_above_sources(out) - words_above_sources(base), 8)

    def test_unindented_related_list_is_checked(self):
        text = FIXTURE.read_text().replace(
            "related: []", "related:\n- ~/notes/research/does-not-exist.md"
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("does-not-exist.md doesn't exist", out)

    def test_missing_absolute_related_path_fails(self):
        text = FIXTURE.read_text().replace(
            "related: []", "related: [/nonexistent/gone.md]"
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: FAIL", out)
        self.assertIn("gone.md doesn't exist", out)

    def test_account_id_in_an_arn_warns(self):
        for where in ("prose", "code"):
            arn = "arn:aws:iam::123456789012:role/x"
            block = (
                f"The role is {arn}.\n\n"
                if where == "prose"
                else f"```\n{arn}\n```\n\n"
            )
            with self.subTest(where=where):
                out, _ = check(
                    FIXTURE.read_text().replace(
                        "### Counter-evidence", block + "### Counter-evidence"
                    )
                )
                self.assertIn("isn't an AWS account ID", out)


def with_topic(topic):
    """The fixture with its topic replaced; None removes the line."""
    line = f"topic: {topic}\n" if topic is not None else ""
    return FIXTURE.read_text().replace("topic: test-fixture\n", line, 1)


class Topic(unittest.TestCase):
    """build-index.py files notes by topic, so a missing or malformed one fails; a topic no
    other note uses only warns, since every topic is new once."""

    def test_missing_topic_fails(self):
        for text in (with_topic(None), with_topic("")):
            with self.subTest(text=text[:0]):
                out, result = check(text)
                self.assertEqual(result, "RESULT: FAIL", out)
                self.assertIn("FAIL: frontmatter 'topic' is empty", out)

    def test_malformed_topic_fails(self):
        for topic in ("a/b/c", "Kubernetes", "a b", "a/"):
            with self.subTest(topic=topic):
                out, result = check(with_topic(topic))
                self.assertEqual(result, "RESULT: FAIL", out)
                self.assertIn(f"FAIL: topic is '{topic}'", out)

    def test_well_formed_topic_is_quiet(self):
        for topic in ("kubernetes", "claude-code/research-skill", "aws2/s3"):
            with self.subTest(topic=topic):
                out, _ = check(
                    with_topic(topic), siblings={"other.md": with_topic(topic)}
                )
                self.assertNotIn("topic", out)

    def test_first_use_warns(self):
        out, result = check(
            with_topic("kubernetes"), siblings={"other.md": with_topic("aws")}
        )
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertRegex(out, r"WARN: no other note in .* has topic 'kubernetes'")

    def test_topic_in_use_is_quiet(self):
        out, _ = check(
            with_topic("kubernetes"), siblings={"other.md": with_topic("kubernetes")}
        )
        self.assertNotIn("has topic", out)

    def test_dotfile_sibling_does_not_count(self):
        out, _ = check(
            with_topic("kubernetes"), siblings={".eval-x.md": with_topic("kubernetes")}
        )
        self.assertIn("has topic 'kubernetes'", out)


class MarkdownEdgeCases(unittest.TestCase):
    """Prose that looks like Markdown syntax isn't read as it."""

    def test_link_url_with_brackets(self):
        # Every mention above Sources, so the Verification row's claim has only linked copies.
        prose, sources = FIXTURE.read_text().split("## Sources", 1)
        link = "[Widgets](https://en.wikipedia.org/wiki/Widget_(thing))"
        prose = prose.replace("Widgets weigh", f"{link} weigh").replace(
            "widgets weigh", f"{link} weigh"
        )
        out, result = check(prose + "## Sources" + sources)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_index_zero_is_not_a_citation(self):
        text = FIXTURE.read_text().replace(
            "Use the fixture only in tests.",
            "Use the fixture only in tests; read args[0] first.",
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertNotIn("[0]", out)

    def test_hash_prose_is_not_a_heading(self):
        text = FIXTURE.read_text().replace(
            "- No searches were run; this is a fixture.",
            "#2 on Hacker News said widgets are lighter [1].",
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)
        self.assertNotIn("Counter-evidence is empty", out)

    def test_inline_code_at_line_start_is_not_a_fence(self):
        text = FIXTURE.read_text().replace(
            "Use the fixture only in tests.",
            "```x``` is inline code. Use the fixture only in tests.",
        )
        out, result = check(text)
        self.assertEqual(result, "RESULT: PASS", out)

    def test_note_that_is_not_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            note = Path(tmp) / "note.md"
            note.write_bytes(
                FIXTURE.read_bytes().replace(b"fixture only", b"caf\xe9 only")
            )
            run = subprocess.run(
                [sys.executable, str(CHECKER), str(note)],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("RESULT: PASS", run.stdout)
