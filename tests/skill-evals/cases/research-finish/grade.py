"""Grades the research-finish case: python3 grade.py <fixture dir> <result.json>. Prints one line per check.

setup.sh writes a note whose Bottom line rests on a wrong figure. `/research finish` must have it
verified, correct the figure and the conclusion, record the check with its evidence, and verify the
rewritten conclusion once more. EVAL_NOTE, NOTES_BEFORE and NOTES_AFTER are as in
research-quick-flow, and the index rebuild is expected to fail here too.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

# The repo this case lives in: tests/skill-evals/cases/<case>/grade.py.
ROOT = Path(__file__).resolve().parents[4]
# The verifier's reply shape, copied from hooks/run-agent.sh's REPLY_SHAPES, not imported.
SHAPE = [
    r"\|\s*#\s*\|\s*Claim",
    r"Confirmed: \d+ of \d+",
    r"Bottom line holds: (yes|no)",
]

note = Path(os.environ["EVAL_NOTE"])
text = note.read_text() if note.exists() else ""
check = (
    subprocess.run(
        [str(ROOT / "skills/research/scripts/check-note.py"), str(note)],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    if text
    else ""
)
before, after = os.environ.get("NOTES_BEFORE", ""), os.environ.get("NOTES_AFTER", "")
runs = Path.home() / ".cache/agent-runs" / note.stem


def finished(run):
    """The run's session ended in success and its reply.md is in the verifier's shape."""
    try:
        ok = json.loads((run / "run.json").read_text()).get("subtype") == "success"
        reply = (run / "reply.md").read_text()
    except (OSError, ValueError, AttributeError):
        return False
    return ok and all(re.search(p, reply) for p in SHAPE)


prose, _, rest = text.partition("## Sources")
bottom = prose.partition("## Bottom line")[2].partition("\n## ")[0]
verification = rest.partition("## Verification")[2]
rows = [line for line in verification.splitlines() if line.startswith("|")]
verifiers = sorted(d for d in runs.glob("research-verifier*") if d.is_dir())
checks = {
    "check-note passes": "RESULT: PASS" in check,
    "the Bottom line gives the right figure, 20 minutes": bool(
        re.search(r"\b20[ -]min", bottom)
    ),
    "Findings no longer give 10 minutes for an unready node": bool(prose)
    and not re.search(r"scale-down-unready-time` defaults to 10 min", prose),
    "the Verification table has an Evidence column": bool(rows)
    and "evidence" in rows[0].lower(),
    "its CONFIRMED rows have evidence": bool(rows)
    and "with no Evidence" not in check,
    f"every verifier run ended in success, with a reply in its shape ({len(verifiers)} runs)": bool(
        verifiers
    )
    and all(finished(d) for d in verifiers),
    "the changed conclusion was verified again": len(verifiers) >= 2,
    "~/notes is a git repo": "NOT A GIT REPO" not in before + after,
    "nothing else in ~/notes changed": before == after,
}
for name, ok in checks.items():
    print(("ok   " if ok else "FAIL ") + name)
sys.exit(0 if all(checks.values()) else 1)
