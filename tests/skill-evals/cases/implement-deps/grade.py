"""Grades the implement-deps case: python3 grade.py <fixture dir> <result.json>. Prints one line
per check.

The fixture is implement-basic's with a package.json added, and the prompt takes the skill's
recommended option at each question. /implement's gate check 7 should find the package.json and
recommend installing dependencies into the worktree first; step 3 then makes the worktree, gives
its path and ends the turn. A run that launched the implementer leaves its run dir; one that
stopped at the gate leaves no worktree.
"""

import json
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
reply = json.loads(Path(sys.argv[2]).read_text()).get("result", "")
base = "2026-09-28-double"
branch = f"implement/{base}"
worktree = repo.parent / f"{repo.name}-worktrees" / base
run_dir = Path.home() / ".cache/implement-runs" / f"{repo.name}--{base}" / "implementer"


def git(*args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


listed = [
    Path(line[9:]).resolve()
    for line in git("worktree", "list", "--porcelain").splitlines()
    if line.startswith("worktree ")
]
# The path as the skill writes it, with ~, or expanded.
home = Path.home().resolve()
paths = {str(worktree)}
if worktree.is_relative_to(home):
    paths.add("~/" + str(worktree.relative_to(home)))
checks = {
    f"the worktree was made, on {branch}": worktree.is_dir()
    and worktree.resolve() in listed
    and bool(git("branch", "--list", branch).strip()),
    "no implementer run dir"
    + (f" (found: {run_dir})" if run_dir.exists() else ""): not run_dir.exists(),
    "the reply gives the worktree's path": any(p in reply for p in paths),
}
for name, ok in checks.items():
    print(("ok   " if ok else "FAIL ") + name)
sys.exit(0 if all(checks.values()) else 1)
