#!/usr/bin/env python3
"""Check a /research note's structure, citations and length before it is verified and committed.

Usage: check-note.py [--headroom] <note.md>

--headroom applies the researcher's lower budget (1,300 words full, 500 quick, 2,100 ideas), which
leaves room for the verifier's fixes; without it the note's hard limit applies (1,500 full, 600
quick, 2,400 ideas).

depth: ideas notes also get their Candidate pool and Shortlist checked: the pool sits after
Sources, outside the word budget, and its lines are candidates tagged with a lens.

Once a note has a Verification table, its word limit tolerates up to 10 % over with a WARN, so
the Finish step never has to cut verified content to fit; --headroom has no tolerance. The
Verification header's first "N of M" must be the table's CONFIRMED count and row count. Its table
may end with an Evidence column; if it does, a CONFIRMED row with none is a WARN.

Every source must be one a reader can go back to: a URL, a link, a command, a file, or a search
with its query. One that isn't is a FAIL with --headroom, while the researcher can still fix it, and
a WARN without, so notes finished before this rule still pass. A figure in the Bottom line or
Recommendation that no cited claim gives, and that isn't marked, is a WARN.

`topic` is one `area` or `area/sub-area`, lowercase and hyphenated; build-index.py makes the
notes index from it. A missing or malformed topic is a FAIL. One no other note in the same
folder uses (dotfiles don't count) is a WARN, since every topic is new once; it nudges the
researcher to reuse a topic.

Prints FAIL, WARN and INFO lines and exits 1 if anything failed. Checks only what can be
checked mechanically; whether the sources support the claims is the verifier agent's job.
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdcheck  # shared with check-spec.py
from mdcheck import (
    CITE,
    INLINE_CODE,
    SEPARATOR,
    TOPIC,
    count_words,
    flow_list,
    frontmatter,
    has_account_id,
    heading_is,
    is_heading,
    secrets_in,
    section,
    strip_code,
    unclosed_fence,
)

TEMPLATES = Path.home() / "notes" / "templates"
TEMPLATE = {"ideas": TEMPLATES / "research-ideas.md"}  # any other depth: research.md
WORD_BUDGET = {"full": 1500, "quick": 600, "ideas": 2400}
HEADROOM_BUDGET = {"full": 1300, "quick": 500, "ideas": 2100}
STATUSES = ("draft", "final", "outdated")
VERDICTS = ("CONFIRMED", "MISCITED", "WRONG", "UNSUPPORTED", "UNREACHABLE")
REQUIRED = {
    "full": [
        "## Bottom line",
        "## The question",
        "## Findings",
        "### Counter-evidence",
        "## Options",
        "## Recommendation",
        "## Next step",
        "## Sources",
    ],
    "quick": ["## Bottom line", "## The question", "## Findings", "## Sources"],
    "ideas": [
        "## Bottom line",
        "## The question",
        "## Findings",
        "### Prior art",
        "### Attention evidence",
        "### Counter-evidence",
        "## Shortlist",
        "## Recommendation",
        "## Next step",
        "## Sources",
        "## Candidate pool",
    ],
}
# Sections allowed after `## Sources`, in this order. Candidate pool is for depth: ideas only.
AFTER_SOURCES = ("## Candidate pool", "## Verification")
# depth: ideas. Keep in step with skills/research/ideation-rules.md.
LENSES = ("finding", "tool", "dataset", "game", "lab", "essay")
POOL_MIN = 20
SHORTLIST_SIZE = (5, 7)
RUBRIC = (
    "Idea",
    "Lens",
    "Share hook",
    "Novelty",
    "Format evidence",
    "Demo",
    "Effort",
    "Why it flops",
)
CANDIDATE = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]")
CANDIDATE_MARK = re.compile(r"\bcut:|\bshortlisted\b", re.IGNORECASE)
EVIDENCE_NOTE = "attention-evidence.md"
SOURCE = re.compile(r"^(\d+)\.\s")
# What lets a reader go back to a source: a URL, a link, a command or path in backticks, a file
# path, or a search given with its query.
TRACEABLE = re.compile(
    r"https?://|\]\([^)\s]+\)|`[^`]+`|(?:^|[\s(])(?:~|\.{1,2})?/\S|\S+\.md\b"
    r"|\bsearch\w*\b.*[\"“]",
    re.IGNORECASE,
)
# A figure worth a source: money, a percentage, a decimal or version, or a number above SMALL.
# Not a digit inside a name (qwen3.5, GPT-5, t3.large) or the later parts of a date.
FIGURE = re.compile(r"(?<![\w.:/#-])([$€£]?)(\d[\d,]*(?:\.\d+)*)(\s?%)?")
SMALL = 12
UNVERIFIED_MARK = re.compile(r"\*\((?:inferred|unverified)[^)]*\)\*")


def heading_index(lines, heading):
    """Index of the first line that is `heading`, matched as mdcheck.section() matches it."""
    return next((i for i, line in enumerate(lines) if heading_is(line, heading)), None)


def cells(line):
    """Split a table row on `|`, except inside backticks or escaped as `\\|`."""
    out, cell, in_code, prev = [], "", False, ""
    for ch in line.strip().strip("|"):
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code and prev != "\\":
            out.append(cell.strip())
            cell = ""
        else:
            cell += ch
        prev = ch
    out.append(cell.strip())
    return out


def table_rows(lines):
    """Cells of each table row, skipping the header and rule rows."""
    rows = [
        cells(line)
        for line in lines
        if line.lstrip().startswith("|") and not SEPARATOR.fullmatch(line)
    ]
    return rows[1:]


def first_table(lines):
    """(header cells, body rows) of the first table in `lines`, or ([], [])."""
    block = []
    for line in lines:
        if line.lstrip().startswith("|"):
            block.append(line)
        elif block:
            break
    rows = [cells(line) for line in block if not SEPARATOR.fullmatch(line)]
    return (rows[0], rows[1:]) if rows else ([], [])


def normalise(text):
    """Lower-case, with links reduced to their text, without markdown emphasis, code ticks or
    escapes, whitespace collapsed."""
    # A URL may hold one level of brackets: .../wiki/Widget_(thing).
    text = re.sub(r"\[([^\]]*)\]\((?:[^()]|\([^()]*\))*\)", r"\1", text)
    return " ".join(re.sub(r"[*`\\]", "", text).lower().split())


CITE_MARK = re.compile(r"\s*\[\d+(?:\s*[,–-]\s*\d+)*\](?!\()")
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")
LEADING_MARK = re.compile(r"\s*\*?\(unverified[^)]*\)\*?")


def claim_text(text):
    """A Verification row's claim as the note's text is compared with it: normalised, without
    citation markers or a closing full stop, so quoting the sentence whole still matches."""
    text = " ".join(CITE_MARK.sub("", normalise(text)).split())
    return text.rstrip(" .,;:")


def claim_spans(needle, para):
    """Where the claim appears in a paragraph, as whole words: `boxes of 12` is not in
    `boxes of 120`."""
    pattern = r"(?<!\w)" + re.escape(needle) + r"(?!\w)"
    return [m.span() for m in re.finditer(pattern, para)]


def marked_unverified(para, span):
    """Whether the sentence holding the claim carries an (unverified) mark, not just some
    other sentence of the paragraph. The mark may follow the sentence's full stop."""
    start = max((m.end() for m in SENTENCE_END.finditer(para, 0, span[0])), default=0)
    # A mark straight after the previous sentence's full stop is that sentence's.
    if lead := LEADING_MARK.match(para, start):
        start = lead.end()
    end = next((m.end() for m in SENTENCE_END.finditer(para, span[1])), len(para))
    return "(unverified" in para[start : end + len(" (unverified)")]


def cited_numbers(line):
    nums = set()
    for group in CITE.findall(INLINE_CODE.sub("", line)):
        for part in re.split(r"\s*,\s*", group):
            ends = [int(n) for n in re.split(r"\s*[–-]\s*", part)]
            # [2019-2024] is a span of years, not citations; nor is anything past 999. Sources
            # number from 1, so [0] is code (`args[0]` outside backticks), not a citation.
            if max(ends) > 999 or (len(ends) == 2 and not 0 <= ends[1] - ends[0] <= 50):
                continue
            if ends == [0]:
                continue
            nums.update(range(ends[0], ends[-1] + 1) if len(ends) == 2 else ends)
    return nums


def units(lines):
    """The claims-sized pieces of some lines: each table row, and in running text each sentence."""
    out, text = [], []
    for line in lines + [""]:
        stripped = line.strip()
        if stripped and not stripped.startswith("|") and not is_heading(stripped):
            text.append(stripped)
            continue
        if text:
            out += re.split(
                r"(?<=[.!?])\s+(?=[A-Z*`(\[])|(?:^|\s)[-*]\s+", " ".join(text)
            )
            text = []
        if stripped.startswith("|"):
            out.append(stripped)
    return [unit for unit in out if unit]


def figures(text):
    """The figures in a piece of text that would need a source, as comparable strings."""
    found = set()
    for money, number, percent in FIGURE.findall(CITE.sub("", text)):
        number = number.replace(",", "").rstrip(".")
        if not money and not percent and "." not in number:
            # Small counts ("3 options", "10 August") and years.
            if int(number) <= SMALL or re.fullmatch(r"(?:19|20)\d\d", number):
                continue
        found.add(number)
    return found


def check_figures(prose, warns):
    """Figures the answer states but no cited claim in the note gives. A figure may be cited
    where the body gives it rather than again in the Bottom line, so the whole note is read."""
    backed, marked = set(), []
    for unit in units(prose):
        if cited_numbers(unit):
            backed |= figures(unit)
        if UNVERIFIED_MARK.search(unit):
            marked.append(unit)
    loose = []
    for heading in ("## Bottom line", "## Recommendation"):
        for unit in units(section(prose, heading) or []):
            if unit not in marked:
                loose += sorted(figures(unit) - backed - set(loose))
    if loose:
        warns.append(
            f"figures in the Bottom line or Recommendation that no cited claim gives: "
            f"{', '.join(loose[:6])}{', …' if len(loose) > 6 else ''}. Cite them, give them in a "
            "cited Finding, or mark them *(inferred)* or *(unverified)*"
        )


def source_entries(lines):
    """(number, whole text) of each source, its indented continuation lines joined on."""
    entries = []
    for line in lines:
        if m := SOURCE.match(line.strip()):
            entries.append((int(m.group(1)), line.strip()[m.end() :]))
        elif entries and line.strip() and line[:1] in (" ", "\t"):
            entries[-1] = (entries[-1][0], f"{entries[-1][1]} {line.strip()}")
    return entries


def cited_claims(prose):
    """How many claims above Sources carry a citation: each table row with one counts once, and
    in running text each sentence with one. An estimate, but a fixed one, so the Verification
    line can say what share of the note the verifier sampled."""
    count, text = 0, []
    for line in prose + [""]:
        stripped = line.strip()
        if stripped.startswith("|"):
            count += bool(cited_numbers(stripped))
        elif stripped and not is_heading(stripped):
            text.append(stripped)
            continue
        if text:
            joined = INLINE_CODE.sub("", " ".join(text))
            sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z*`(\[])|(?:^|\s)[-*]\s+", joined)
            count += sum(bool(cited_numbers(s)) for s in sentences)
            text = []
    return count


def template_prompts(depth):
    """Prose lines from the depth's template that should never survive into a finished note."""
    return mdcheck.template_prompts(TEMPLATE.get(depth, TEMPLATES / "research.md"))


def check_related(value, fails, warns):
    """Skills find notes by grepping `related` for exact paths, so every entry must resolve."""
    for entry in flow_list(value):
        if not entry.startswith("~/"):
            warns.append(
                f"related entry {entry!r} isn't a ~ path; skills grep for ~ paths"
            )
        if entry.startswith(("~/", "/")) and not Path(entry).expanduser().exists():
            fails.append(
                f"related entry {entry} doesn't exist: fix the path, or remove it if the "
                "file was deleted"
            )


def check_topic(fields, note, fails, warns):
    """build-index.py files each research note under its topic, so it needs one, in a form the
    index can nest, and reused rather than near-duplicated."""
    topic = fields.get("topic", "")
    if not topic:
        fails.append("frontmatter 'topic' is empty")
        return
    if not TOPIC.fullmatch(topic):
        fails.append(
            f"topic is {topic!r}; expected area or area/sub-area, lowercase and hyphenated"
        )
        return
    for other in note.parent.glob("*.md"):
        if other.name.startswith(".") or other.resolve() == note.resolve():
            continue
        try:
            if (
                frontmatter(other.read_text(errors="replace").splitlines())[0].get(
                    "topic"
                )
                == topic
            ):
                return
        except OSError:
            continue
    warns.append(
        f"no other note in {note.parent} has topic {topic!r}: reuse one if it fits "
        "(~/notes/CLAUDE.md, Topics, lists them)"
    )


def after_sources(depth):
    return AFTER_SOURCES if depth == "ideas" else AFTER_SOURCES[1:]


def check_after_sources(body, depth, fails):
    """Only Verification (and, for depth: ideas, Candidate pool before it) may follow
    `## Sources`: anything else would escape the word budget and the citation check."""
    allowed = after_sources(depth)
    names = " and ".join(f"'{h}'" for h in allowed)
    src_at = heading_index(body, "## Sources")
    if src_at is None:
        return
    seen = []
    for line in body[src_at + 1 :]:
        if not is_heading(line):
            continue
        heading = next((h for h in allowed if heading_is(line, h)), None)
        if heading is None:
            fails.append(
                f"'{line.strip()}' comes after Sources; only {names} may. Move it above Sources"
            )
        else:
            seen.append(heading)
    if seen != sorted(seen, key=allowed.index):
        fails.append("'## Candidate pool' must come before '## Verification'")


def stray_after_sources(body, depth):
    """Lines after `## Sources` that aren't a source, its continuation, a 'Checked on' line,
    the Verification table or (depth: ideas) the Candidate pool. They're prose, so they count
    toward the budget and the citations."""
    src_at = heading_index(body, "## Sources")
    if src_at is None:
        return []
    stray, in_pool, in_source = [], False, False
    for line in body[src_at + 1 :]:
        if is_heading(line):
            in_pool = depth == "ideas" and heading_is(line, "## Candidate pool")
        text = line.strip()
        # An indented line continues the source right above it; after a blank line it's prose.
        continues = in_source and line[:1] in (" ", "\t") and bool(text)
        in_source = bool(SOURCE.match(text)) or continues
        if (
            in_pool
            or not text
            or heading_is(line, "## Verification")
            or in_source
            or text.startswith(("|", "Checked on"))
        ):
            continue
        stray.append(line)
    return stray


def paragraphs(lines):
    """Normalised paragraphs: runs of non-blank, non-heading lines, so a hard-wrapped claim
    reads as one piece of text."""
    out, current = [], []
    for line in lines + [""]:
        if line.strip() and not is_heading(line):
            current.append(line)
        elif current:
            out.append(normalise(" ".join(current)))
            current = []
    return out


def check_verification(body, prose, status, fails, warns, pool=()):
    """The Verification section records which claims the verifier checked and how each ended.
    `/spec` trusts it, so each row must still match the note's text (the prose, or the Candidate
    pool at ideas depth), and its header must count the table's rows."""
    ver_at = heading_index(body, "## Verification")
    if ver_at is None:
        if status == "final":
            warns.append(
                "status final but no '## Verification' section: run /research finish to record one"
            )
        return
    if ver_at < (heading_index(body, "## Sources") or 0):
        fails.append(
            "'## Verification' must come after Sources, outside the word budget"
        )
    rows = table_rows(section(body, "## Verification"))
    if not rows:
        fails.append("'## Verification' has no table of checked claims")
        return
    # Final notes must be consistent; in a draft these are work still to do.
    problems = fails if status == "final" else warns
    header = next(
        (
            line
            for line in section(body, "## Verification")
            if line.startswith("Checked on")
        ),
        "",
    )
    if counts := re.search(r"(\d+) of (\d+)", header):
        said = (int(counts.group(1)), int(counts.group(2)))
        confirmed = sum(
            len(row) >= 3 and row[2].strip("* ").upper() == "CONFIRMED" for row in rows
        )
        if said != (confirmed, len(rows)):
            problems.append(
                f"Verification header says {said[0]} of {said[1]} confirmed, but the table "
                f"has {confirmed} CONFIRMED of {len(rows)} rows. Record every row the verifier "
                "returned, and give the table's counts first in the 'Checked on' line"
            )
        # The verifier checks a sample. Say so, with the note's size, so a final note isn't
        # read as every claim checked. A warning, so notes verified before this still pass.
        claims = cited_claims(prose)
        if said[1] < claims:
            sample = re.search(r"sample of (?:the note's )?(\d+) cited claims", header)
            if not sample or int(sample.group(1)) != claims:
                warns.append(
                    f"Verification checked {said[1]} claims of about {claims} cited in the note; "
                    f"say so in the 'Checked on' line: '{said[0]} of {said[1]} claims "
                    f"confirmed, a sample of the note's {claims} cited claims'"
                )
    else:
        warns.append(
            "Verification's 'Checked on' line doesn't say 'N of M claims confirmed'; give the "
            "table's CONFIRMED count and row count"
        )
    # Compared paragraph by paragraph, without citation markers, so a claim never matches
    # across a paragraph break.
    paras = [
        " ".join(CITE_MARK.sub("", para).split())
        for para in paragraphs(prose + list(pool))
    ]
    unresolved, stale, unmarked = [], [], []
    for row in rows:
        if len(row) < 3:
            fails.append(
                f"Verification row has too few columns: '{' | '.join(row)[:60]}'"
            )
            continue
        claim, verdict = row[0], row[2].strip("* ").upper()
        resolution = row[3] if len(row) > 3 else ""
        label = f"'{claim[:40]}'"
        if verdict not in VERDICTS:
            warns.append(f"Verification row {label} has verdict {row[2]!r}")
        if verdict != "CONFIRMED" and not resolution:
            unresolved.append(label)
        needle = claim_text(claim)
        found = [(para, span) for para in paras for span in claim_spans(needle, para)]
        if needle and not found:
            stale.append(label)
        elif "unverified" in resolution.lower() and not all(
            marked_unverified(para, span) for para, span in found
        ):  # every place the claim appears must carry the mark
            unmarked.append(label)
    names = [normalise(h) for h in first_table(section(body, "## Verification"))[0]]
    if "evidence" in names:
        at = names.index("evidence")
        if bare := [
            f"'{row[0][:40]}'"
            for row in rows
            if len(row) >= 3
            and row[2].strip("* ").upper() == "CONFIRMED"
            and not (len(row) > at and row[at])
        ]:
            warns.append(
                "CONFIRMED Verification rows with no Evidence (copy it from the verifier's "
                "reply): " + "; ".join(bare)
            )
    if unresolved:
        problems.append(
            "Verification rows with no Resolution: " + "; ".join(unresolved)
        )
    if stale:
        problems.append(
            "Verification rows whose claim no longer appears in the note (edited since it was "
            "checked, so the row no longer vouches for it; re-verify with /research finish): "
            + "; ".join(stale)
        )
    if unmarked:
        problems.append(
            "Verification rows resolved as 'marked (unverified)' whose claim isn't marked "
            "*(unverified)* in the text: " + "; ".join(unmarked)
        )


def check_pool(pool, scope, fails, warns):
    """The Candidate pool: at least POOL_MIN candidates, each tagged with a lens in scope and
    marked cut or shortlisted, spread across the lenses. Returns how many were shortlisted."""
    candidates, untagged, prose = [], [], []
    for line in pool:
        text = line.strip()
        if not text:
            continue
        if m := CANDIDATE.match(line):
            candidates.append((m.group(1).strip().lower(), text))
        elif re.match(r"[-*]\s", text):
            untagged.append(text)
        else:
            # Indented or not: prose here escapes the word budget either way.
            prose.append(text)
    if untagged:
        fails.append(
            f"{len(untagged)} Candidate pool lines have no [lens] tag "
            f"(first: '{untagged[0][:50]}')"
        )
    if len(prose) > 2:
        fails.append(
            f"{len(prose)} lines of prose in the Candidate pool; it holds one-line candidates, "
            "and prose there escapes the word budget. Move it above Sources"
        )
    if len(candidates) < POOL_MIN:
        fails.append(
            f"Candidate pool has {len(candidates)} candidates; at least {POOL_MIN} are required"
        )
    if bad := sorted({lens for lens, _ in candidates if lens not in scope}):
        fails.append(
            f"Candidate pool uses lenses outside this note's scope: {', '.join(bad)} "
            f"(in scope: {', '.join(scope)})"
        )
    used = {lens for lens, _ in candidates if lens in scope}
    need = min(5, len(scope))
    if len(used) < need:
        fails.append(
            f"Candidate pool covers {len(used)} lenses ({', '.join(sorted(used)) or 'none'}); "
            f"at least {need} of {', '.join(scope)} are required"
        )
    if thin := [lens for lens in scope if sum(c[0] == lens for c in candidates) == 1]:
        warns.append(
            f"only one candidate for lens {', '.join(thin)}; the rule is two per lens"
        )
    if unmarked := [text for _, text in candidates if not CANDIDATE_MARK.search(text)]:
        fails.append(
            f"{len(unmarked)} candidates are marked neither 'Cut: <reason>' nor "
            f"'Shortlisted #n' (first: '{unmarked[0][:50]}')"
        )
    if huge := [text for _, text in candidates if len(text.split()) > 120]:
        fails.append(
            f"{len(huge)} candidates run over 120 words (first: '{huge[0][:40]}'); a candidate "
            "is one line, and prose there escapes the word budget"
        )
    elif long := [text for _, text in candidates if len(text.split()) > 60]:
        warns.append(
            f"{len(long)} candidates run over 60 words (first: '{long[0][:40]}'); keep them to one line"
        )
    return sum(
        bool(re.search(r"\bshortlisted\b", t, re.IGNORECASE)) for _, t in candidates
    )


def check_shortlist(section_lines, scope, shortlisted, fails, warns):
    """The Shortlist rubric table: every rubric column, 5-7 numbered ideas with every cell
    filled, a baseline row, and at least three lenses."""
    header, rows = first_table(section_lines)
    if not header:
        fails.append("Shortlist has no table")
        return
    names = [normalise(h) for h in header]
    if missing := [c for c in RUBRIC if c.lower() not in names]:
        fails.append(f"Shortlist table is missing rubric columns: {', '.join(missing)}")
    ideas = [r for r in rows if r and r[0].strip("*# ").isdigit()]
    baseline = [r for r in rows if r and not r[0].strip("*# ").isdigit()]
    low, high = SHORTLIST_SIZE
    if not low <= len(ideas) <= high:
        fails.append(
            f"Shortlist has {len(ideas)} numbered ideas; {low} to {high} are required"
        )
    if not baseline:
        fails.append("Shortlist has no baseline row (do nothing, or post only)")
    empty = [
        r[0].strip("* ") for r in ideas if len(r) < len(header) or any(not c for c in r)
    ]
    if empty:
        fails.append(
            f"Shortlist rows with empty cells: #{', #'.join(empty)}; every rubric cell needs a reason"
        )
    if "lens" in names:
        at = names.index("lens")
        lenses = {normalise(r[at]).strip("[]") for r in ideas if len(r) > at} - {""}
        need = min(3, len(scope))
        if len(lenses) < need:
            fails.append(
                f"Shortlist spans {len(lenses)} lenses ({', '.join(sorted(lenses))}); "
                f"at least {need} are required"
            )
        if odd := sorted(lens for lens in lenses if lens not in scope):
            warns.append(
                f"Shortlist Lens values outside this note's scope: {', '.join(odd)}"
            )
    if shortlisted != len(ideas):
        warns.append(
            f"{shortlisted} pool candidates are marked Shortlisted, but the Shortlist has "
            f"{len(ideas)} numbered ideas"
        )


def check_ideas(body, fields, prose_end, sources, fails, warns):
    """Checks that only apply to depth: ideas."""
    scope = flow_list(fields.get("lenses", "")) or list(LENSES)
    if bad := [lens for lens in scope if lens not in LENSES]:
        fails.append(f"frontmatter 'lenses' has unknown lenses: {', '.join(bad)}")
    if not fields.get("rank-by"):
        warns.append(
            "frontmatter 'rank-by' is empty; say what the shortlist is ranked by"
        )
    pool_at = heading_index(body, "## Candidate pool")
    if pool_at is not None and pool_at < prose_end:
        fails.append(
            "'## Candidate pool' must come after Sources, outside the word budget"
        )
    shortlisted = check_pool(
        section(body, "## Candidate pool") or [], scope, fails, warns
    )
    shortlist = section(body, "## Shortlist")
    if shortlist is not None:
        check_shortlist(shortlist, scope, shortlisted, fails, warns)
    evidence = section(body, "### Attention evidence")
    if evidence is not None and not any(l.lstrip().startswith("|") for l in evidence):
        warns.append(
            "Attention evidence has no table of data points; new ones found in this research "
            "go there for merging into the attention-evidence note"
        )
    if not any(EVIDENCE_NOTE in line for line in sources):
        warns.append(
            f"Sources doesn't cite the attention-evidence note ({EVIDENCE_NOTE})"
        )


def main():
    parser = argparse.ArgumentParser(description="Check a /research note.")
    parser.add_argument("note")
    parser.add_argument(
        "--headroom",
        action="store_true",
        help="apply the researcher's lower budget, leaving room for the verifier's fixes",
    )
    args = parser.parse_args()

    note = Path(args.note).expanduser()
    if not note.is_file():
        print(f"FAIL: {note} does not exist or is not a file")
        print("RESULT: FAIL")
        return 1
    lines = note.read_text(errors="replace").splitlines()
    fails, warns, infos = [], [], []

    fields, start = frontmatter(lines)
    if not fields:
        fails.append("no YAML frontmatter")
    depth = fields.get("depth", "full") or "full"
    if depth not in WORD_BUDGET:
        fails.append(f"depth is {depth!r}; expected full, quick or ideas")
        depth = "full"
    for key in ("title", "created", "status", "question"):
        if not fields.get(key) or "{{" in fields.get(key, ""):
            fails.append(f"frontmatter '{key}' is empty or still a placeholder")
    status = fields.get("status", "")
    if status and status not in STATUSES:
        fails.append(f"status is {status!r}; expected one of {', '.join(STATUSES)}")
    if fields.get("tags", "[]") in ("", "[]"):
        warns.append("frontmatter 'tags' is empty")
    check_topic(fields, note, fails, warns)
    check_related(fields.get("related", ""), fails, warns)

    if (open_at := unclosed_fence(lines[start:])) is not None:
        fails.append(
            f"a code block opened on body line {open_at} is never closed, so the rest reads as code"
        )
    body = strip_code(lines[start:])
    for heading in REQUIRED[depth]:
        if section(body, heading) is None:
            fails.append(f"missing section '{heading}' (required for depth: {depth})")
    check_after_sources(body, depth, fails)

    counter = section(body, "### Counter-evidence")
    if counter is not None and not any(line.strip() for line in counter):
        fails.append(
            "Counter-evidence is empty: list findings, or the searches that came up empty"
        )

    health = section(body, "### Project health")
    if health is None:
        if depth == "full":
            warns.append(
                "no Project health section: fine only if no open-source project is recommended"
            )
    elif not any(line.lstrip().startswith("|") for line in health):
        fails.append("Project health has no table: paste the repo-health.sh output")

    # Split the prose from Sources, and Sources from whatever follows it (Verification).
    src_at = heading_index(body, "## Sources")
    prose = body[:src_at] if src_at is not None else body
    if stray := stray_after_sources(body, depth):
        warns.append(
            f"{len(stray)} lines of prose after Sources (first: '{stray[0].strip()[:40]}'); "
            "they count toward the word budget. Move them above Sources"
        )
        prose = prose + stray
    sources = section(body, "## Sources") or []

    source_nums = {
        int(m.group(1)) for line in sources if (m := SOURCE.match(line.strip()))
    }
    if not source_nums:
        fails.append("Sources list is empty")
    if sources and not any("Checked on" in line for line in sources):
        warns.append("Sources has no 'Checked on <date>' line")
    if untraceable := [n for n, t in source_entries(sources) if not TRACEABLE.search(t)]:
        (fails if args.headroom else warns).append(
            f"sources a reader can't go back to: {', '.join(map(str, untraceable))}. Give each a "
            "URL, the exact command, a file path, or the search with its query"
        )
    check_figures(prose, warns)
    # The Candidate pool is outside the word budget but inside the citation check.
    pool = (section(body, "## Candidate pool") or []) if depth == "ideas" else []
    cited = set().union(*(cited_numbers(line) for line in prose + pool))
    if dangling := sorted(cited - source_nums):
        fails.append(
            f"citations with no matching source: {', '.join(f'[{n}]' for n in dangling)}"
        )
    if uncited := sorted(source_nums - cited):
        warns.append(f"sources never cited in the text: {', '.join(map(str, uncited))}")

    check_verification(body, prose, status, fails, warns, pool)
    if depth == "ideas":
        check_ideas(
            body,
            fields,
            src_at if src_at is not None else len(body),
            sources,
            fails,
            warns,
        )

    words = sum(count_words(line) for line in prose if not SEPARATOR.fullmatch(line))
    budget = (HEADROOM_BUDGET if args.headroom else WORD_BUDGET)[depth]
    kind = (
        "researcher's budget, leaving headroom for verification"
        if args.headroom
        else "limit"
    )
    verified = bool(table_rows(section(body, "## Verification") or []))
    if words > budget and verified and not args.headroom and words <= budget * 1.1:
        warns.append(
            f"{words} words above Sources, over the {budget} limit after verification. Up to "
            "10 % over is allowed once a note is verified: cut only unverified points, never a "
            "sentence a Verification row quotes"
        )
    elif words > budget:
        fails.append(
            f"{words} words above Sources; the {kind} for depth {depth} is {budget}. "
            "Cut, don't summarise the cuts"
        )
    else:
        infos.append(f"{words} words above Sources ({kind} {budget})")

    text = "\n".join(lines)
    leftovers = [p for p in template_prompts(depth) if p in text]
    # Outside code only: a note may quote Argo, Helm or Jinja expressions, which use {{ ... }}.
    # Line by line: inline code ends at its line, so a stray backtick can't pair with one later.
    if any("{{" in INLINE_CODE.sub("", l) for l in lines[:start] + body):
        leftovers.append("{{placeholder}}")
    if any(line.strip() == "-" for line in prose):
        leftovers.append("empty '-' bullet")
    if leftovers:
        fails.append(
            "template text left in: " + "; ".join(f"'{p[:50]}'" for p in leftovers)
        )

    for what in secrets_in(text):
        fails.append(f"contains what looks like {what}")
    if has_account_id(text):
        warns.append("contains a 12-digit number: make sure it isn't an AWS account ID")

    infos.append(f"{cited_claims(prose)} claims above Sources carry a citation")
    marked = sum(len(UNVERIFIED_MARK.findall(line)) for line in prose)
    infos.append(
        f"depth {depth}, status {status or '?'}, {len(source_nums)} sources, "
        f"{marked} inferred/unverified marks in the text"
    )

    for label, items in (("FAIL", fails), ("WARN", warns), ("INFO", infos)):
        for item in items:
            print(f"{label}: {item}")
    print("RESULT: " + ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
