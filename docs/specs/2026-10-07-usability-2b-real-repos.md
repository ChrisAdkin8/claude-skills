---
title: "Usability, part 2b: /implement on real repos"
created: 2026-10-07
status: in-progress # draft | reviewed | in-progress | done | superseded
research: none
idea: none
read-at: b97e323
cite-repo: none
---

# Usability, part 2b: /implement on real repos

## Goal

A repo whose checks need downloaded dependencies is flagged before `/implement` spends anything, with a pause to install them. Until spike question 1 finds a way, the verifier still can't run the checks that need those dependencies: they come back CANNOT-RUN, the implementer runs them in the worktree, where the dependencies are (`skills/implement/SKILL.md:103`), and the report names those work items as checked only by the implementer (:109); a work item whose checks all need them can't pass verification (`skills/implement/verifier.md:60`). When the user's own git work trips the safety check, the message, which already names what changed, also says how to carry on. The report ends with the commands to review, merge and clean up, and the verifier's copies of the code are deleted once used.

Part 2b of the usability series from 2026-10-07. Part 2 was split into 2a and 2b after its two verifier rounds and its cold review, which covered both halves, so each part's record keeps that history. This part has W4 to W7 and `docs/specs/2026-10-07-usability-2a-refuses-early.md` has W1 to W3; part 2's W3 and W4 swapped places, so part 2's W3, dependencies, is W4 here. Part 2a, built on 2026-10-10, added gate checks 5 and 6; W4's check 7 comes after them.

## Decision

- **Dependencies:** flag them and offer a pause after the worktree is made, rather than give either sandbox a network. The containment design keeps both offline, and the user can install into the worktree from their own shell. How the verifier then sees what was installed is spike question 1.
- **Git changes during a run:** keep the stop and make it say how to carry on. `docs/specs/2026-10-03-implementer-snapshot-false-alarm.md`, merged on 2026-10-11, ended the false alarms from `git push -u` and `git worktree add` and names each changed config setting, so W5 adds only the way on: no copies and no diffs, since a config can hold a token in a remote's URL.
- **Closing:** print the commands; `/implement` still never merges, pushes or removes anything.

## Background

Read at `b97e323` on 2026-10-11, after part 2a and the snapshot spec were built; read before at `08570cb` on 2026-10-09, and first at `377b2dd` on 2026-10-07.

**Dependencies.** The implementer runs "with no network" (`hooks/agents/implementer.md:7`; `skills/implement/implementer-settings.json:5-6`). It runs the repo's checks as a baseline, and a check failing there "may stay failing" (`hooks/agents/implementer.md:29`); each work item gets three attempts and then a question (:35). The worktree comes from `git worktree add` (`skills/implement/SKILL.md:62`), and git checks out tracked files only, so ignored folders such as `node_modules` or `.venv` aren't in it. The verifier's sandbox has no network, and its `src/` has no git history (`skills/implement/verifier.md:27`): `prepare-verify.sh` exports the tracked files at the branch's head and each work item's parent (`skills/implement/scripts/prepare-verify.sh:115-116`, `:129-132`), and the verifier can't read under the code folder (`skills/implement/verify-settings.json:7-8`). A work item whose checks all come back CANNOT-RUN makes `Implementation holds: no` (`skills/implement/verifier.md:60`). `docker` is denied to both (`skills/implement/implementer-settings.json:168`; `skills/implement/verify-settings.json:43`). The only repos run end to end are standard-library Python fixtures (`tests/skill-evals/cases/implement-basic/setup.sh:9`, `:18`, `:35`); even this repo's suite had 25 of its 557 tests marked CANNOT-RUN in the verifier (`docs/specs/records/2026-10-02-implement-git-safeguard-record.md:27`). The README says only that the implementer has no network (`README.md:361-362`).

**Git changes during a run.** After each call the launcher compares the repo's git config, hooks and pointers with a snapshot, and stops with exit 4 on any change it doesn't allow (`skills/implement/scripts/run-implementer.sh:656-669`, after the call at `:755` and in the interrupt trap at `:718`). The snapshot keeps each file's mode and SHA-256 (`:304-322`); the shared config's two files are also listed by git itself, so branch tracking and a worktree in git's shape pass, and any other change is named by its setting, as `changed: <file> sets <key>` (`:484-505`). The message ends "run no git command in the repo or the worktree until the user has checked them" (`:665-667`), and the skill stops and tells the user so (`skills/implement/SKILL.md:86`); nothing says how to carry on if the user made the change themselves.

**The end of the road.** The report ends "Don't push, merge or remove the worktree" (`skills/implement/SKILL.md:109`), and `/spec done` leaves the spec and record for the user to commit (`skills/spec/done-step.md:17`). Nothing describes reviewing or merging the branch, removing the worktree or branch, or clearing the caches. Resume re-adds a missing worktree (`skills/implement/SKILL.md:63`), but `git worktree add` refuses a path git still has registered, and `git worktree prune` isn't in the skill's `allowed-tools` (:6-9).

**Copies.** Each verifier round exports the tracked files once for `src/` and once per work item for `before/W<n>/` (`skills/implement/scripts/prepare-verify.sh:115-116`, `:129-132`), and clears only the same round's folder when it runs again (:114). A spike exports once (`skills/spec/scripts/prepare-spike.sh:102-106`). For a 500 MB repo with seven work items that is eight copies, about 4 GB a round, and nothing deletes them.

## Non-goals

- Network for the implementer or verifier, or `docker`.
- Merging, pushing or removing anything from inside `/implement`.
- The false alarms themselves, which `docs/specs/2026-10-03-implementer-snapshot-false-alarm.md` fixed.
- The gate's refusals, hand edits and names, which are part 2a's.

## Design

**Gate, new check 7** (`skills/implement/SKILL.md` step 2), after part 2a's checks 5 and 6:

7. **Dependencies.** Look in the repo root for `package.json`, `pyproject.toml`, `requirements*.txt`, `uv.lock`, `poetry.lock`, `Pipfile`, `Cargo.toml`, `go.mod`, `Gemfile`, `pom.xml`, `build.gradle*` and `composer.json`. If any is there, ask one question before spending: install dependencies into the worktree first (recommended), carry on knowing checks may come back CANNOT-RUN, or stop. On the first answer, step 3 makes the worktree, prints the path and the repo's own install command if its `CLAUDE.md` or CI names one, and ends the turn; the user says when it's done.

**Exit 4.** The git check's message keeps naming each changed file and config setting, and ends: "If you changed this yourself during the run, check it, then run `/implement <spec>` again to carry on. Otherwise, don't run git there until you have." Only that message gets the lines: a ledger changed during a call is a write the sandbox should have stopped (`skills/implement/scripts/run-implementer.sh:648-653`), so its exit 4 keeps telling the user to act on nothing. It shows no diff and keeps no new copy: a config can hold a token in a remote's URL, which is why the launcher deletes its config copies after each check. The skill relays the lines only when exit 4's message names git files.

**Closing.** The report's last lines are the commands, in order, with real paths and the names step 1's Frame builds from `run-name.py`'s output (`skills/implement/SKILL.md:42-44`), printed from a fenced block in step 6 rather than written as inline `git -C` commands, which the skill's tests read as its own: each of those must carry both `-c` flags and match `allowed-tools` (`tests/test_implement_skill.py:31`, `:46-67`).

1. review: `git -C <repo> log --oneline <Started at>..<branch>` and `git -C <repo> diff <Started at>...<branch>`;
2. `/spec done <worktree spec path>`, then commit what it changed in the worktree;
3. merge from the main checkout, the repo's way or `git merge --no-ff <branch>`;
4. `git -C <repo> worktree remove <worktree>`, then `git -C <repo> branch -d <branch>`;
5. optionally, delete `~/.cache/implement-runs/<run name>` and `~/.cache/implement-verify/<safe repo>/<safe basename>`. The ledger stays, as the README asks (`README.md:378`), so the spec's cap keeps counting.

`/spec done`'s report repeats 3 to 5, building the same names itself, since it has no Frame step and runs on the spec in the worktree: the worktree from `git-read.py -C <spec dir> rev-parse --show-toplevel`, the main checkout from the first line of `git-read.py -C <worktree> worktree list`, as git lists the main worktree first ([git-worktree](https://git-scm.com/docs/git-worktree)), and the rest from `run-name.py`, as `/implement`'s Frame does. Resume runs `git worktree prune` and retries once when `worktree add` says the path is registered but missing.

**Copies.** `prepare-verify.sh --clean <scratch>` deletes `src/` and `before/` from a round's folder after the same path checks it already makes, keeping `brief.md`, `reply.md`, `run.json`, `run.err` and the patches; step 5 runs it once the reply is copied into the record. `prepare-verify.sh` takes a new last argument, `--before <Wn>[,<Wn>…]`, and exports `before/W<n>/` only for the items it names, since it runs before the brief is written; step 5.1 passes every work item whose Done when has a half that fails before the change, any it can't be sure of included, and with no `--before` it exports them all, as today. Last, so the step's pre-approved command shape still matches. The verifier's rule changes with it. Today a "fails before" half with no `before/W<n>/` is marked CANNOT-RUN (`skills/implement/verifier.md:26`) and the row is judged on its other half (:56), so an item left out of `--before` by mistake would pass with that half unchecked. Now such a row is CANNOT-RUN as a whole, and goes to the implementer as step 5.5's CANNOT-RUN rows do, so the report names the work item as checked only by the implementer. `prepare-spike.sh --clean <scratch>` does the same for a spike, run from `/spec`'s step 7e after the fold, unless the user asks to keep the throwaway code.

## Work items

### W4: dependencies are flagged before any spend

- **Change:** gate check 7 and the pause in step 3.
- **Files:** `skills/implement/SKILL.md`, `README.md`, `records/README-record.md`, `tests/test_implement_skill.py`, `tests/test_eval_runners.py`, `tests/skill-evals/cases/implement-deps/` (new: `setup.sh`, `prompt.txt`, `location.txt`, `settings.txt`, `grade.py`).
- **Done when:** the new case is `implement-basic`'s fixture with a `package.json` added, and a prompt that takes the skill's recommended option at each question, since today's implement prompts say to stop and report instead (`tests/skill-evals/cases/implement-basic/prompt.txt:3`). Its grader finds the worktree made, no implementer run dir, and the worktree path in the reply, and `tests/test_eval_runners.py` grades it on a synthetic run. `grep -n` finds, in the README's `/implement` stage, a line saying the sandboxes have no network and to install dependencies into the worktree first, and `records/README-record.md` ends with a dated `Not reviewed:` line for it. The case passes on Sonnet and Opus. `implement-basic` itself is unchanged, so W6 and W7 can still check its full run.

### W5: exit 4 says how to carry on

- **Change:** the two-way lines at the end of the git check's exit 4 message, in `git_unchanged()`, not the ledger check's, and the skill relaying them only for the git one.
- **Files:** `skills/implement/scripts/run-implementer.sh`, `skills/implement/SKILL.md`, `tests/test_run_implementer.py`.
- **Done when:** a test that adds a hook file during a stub call gets exit 4 naming the file, the message's last lines holding "run `/implement <spec>` again to carry on" and "Otherwise, don't run git there until you have"; a test that changes the ledger during a call gets exit 4 without those lines; `grep -n 'again to carry on' skills/implement/SKILL.md` finds step 4's exit-4 item relaying it for git files only; the existing exit 4 tests still pass.

### W6: the report ends with the closing commands

- **Change:** the closing lines in step 6, the same in `/spec done`'s report, the prune-and-retry on resume, and a README section, "After /implement".
- **Files:** `skills/implement/SKILL.md`, `skills/spec/done-step.md`, `README.md`, `records/README-record.md`, `tests/test_implement_skill.py`, `tests/test_eval_runners.py`, `tests/skill-evals/cases/implement-basic/grade.py`, `tests/skill-evals/cases/spec-done-implement/grade.py`.
- **Done when:** both graders find `worktree remove` and `branch -d` with real paths in the final reply, after the `/spec done` line in `/implement`'s; the commands sit in a fenced block, and `tests/test_implement_skill.py`'s git-command tests still pass; `tests/test_eval_runners.py`'s synthetic `implement-basic` run (`tests/test_eval_runners.py:984`), and a new synthetic `spec-done-implement` run, each pass with a reply that has those commands and fail without them; a test finds the resume step's `worktree prune` command with both `-c` flags, matching a rule in `allowed-tools`; a test in `tests/test_implement_skill.py` finds `done-step.md` taking the main checkout from `worktree list` and the names from `run-name.py`; the README has the section, with a dated `Not reviewed:` line. The cases pass on Sonnet and Opus.

### W7: the verifier's copies are deleted once used

- **Change:** `--clean` for `prepare-verify.sh` and `prepare-spike.sh`; `--before` for `prepare-verify.sh`, with `verifier.md`'s rule 7 making a row whose "fails before" half finds no `before/W<n>/` CANNOT-RUN as a whole; the skills calling them, with a rule for each `--clean` command in its skill's `allowed-tools`, since the existing rules put the path first; `docs/repo-guide.md`'s lines for the verifier's and the spikes' scripts (`docs/repo-guide.md:30`, `:39`) saying they delete the copy once used; and, once the code is final, the evals the build needs, recorded in `tests/agent-evals/BASELINE.md`.
- **Files:** `skills/implement/scripts/prepare-verify.sh`, `skills/spec/scripts/prepare-spike.sh`, `skills/implement/verifier.md`, `docs/repo-guide.md`, `skills/implement/SKILL.md` (its steps and `allowed-tools`), `skills/spec/spike-step.md`, `skills/spec/SKILL.md` (its `allowed-tools`), `tests/test_prepare_verify.py`, `tests/test_prepare_spike.py`, `tests/test_implement_skill.py`, `tests/test_skill_frontmatter.py`, `tests/test_eval_runners.py`, `tests/skill-evals/cases/implement-basic/grade.py`, `tests/agent-evals/BASELINE.md`.
- **Done when:** new tests show `--clean` removes `src/` and `before/` and keeps the reply, run files and patches; that it refuses any path the export would refuse, a link included; and that `--before W2` gets `before/W2` alone, and no `--before` gets every work item's, as today. A test finds each `--clean` command in its skill's steps and the `allowed-tools` rule it matches. `grep -n 'CANNOT-RUN as a whole' skills/implement/verifier.md` finds rule 7's new sentence. `implement-basic`'s grader finds no `src/` in its V1 folder, and `tests/test_eval_runners.py` fails a synthetic run that has one. The unit tests pass, and a dated `BASELINE.md` section has both eval sets and `implement-deps` on both models, with every case's result and cost.

## Effort

| Item | Estimate | Depends on |
|---|---|---|
| W4 | 3 h, a new eval case | none: part 2a's gate checks are built |
| W5 | 1 h | none: the snapshot spec it waited on landed on 2026-10-11 |
| W6 | 2 h | none |
| W7 | 2 h | none |
| Evals | the implement cases on both models, then both sets on both models | W4 to W7 |

The hours come from reading the scripts and are guesses. Every item changes `skills/implement/`, so the three implement cases run on both models, the first two with their implementer and up to two verifiers on top (`CLAUDE.md:35-38`); W4 adds `implement-deps`, and W6 and W7 change `/spec`'s steps too, so both eval sets run on both models after the build (`CLAUDE.md:23-34`). Both sets on both models cost $15.23 on 2026-10-09, agents included (`tests/agent-evals/BASELINE.md:1725-1726`), and `implement-deps`, which stops before the implementer as `implement-hand-edit` does, should cost about what that case did, $0.15 on Sonnet and $0.27 on Opus (:1701) *(assumption)*: about $15.70 in all.

## Spike questions

1. How can the verifier use dependencies the user installed in the worktree, given that it reads only an export and its sandbox denies the code folder? Experiment: on a small Node fixture with `node_modules` installed in its worktree, try a read-only `allowRead` of that one folder in a rendered `verify-settings.json`, then a hard-linked copy into `src/`; for each, record whether `npm test` passes in the sandbox, how many bytes it adds, and whether the verifier could write through the link.
   Open: deferred to a later part with its own review, since any way it finds changes the verifier's sandbox; the spiker's sandbox can't build the test or run the verifier's, and W4 doesn't need the answer.
2. Which files does the user's ordinary git use change during a run, beyond what the snapshot spec, merged on 2026-10-11, lets through? Experiment: snapshot a repo, then run `git push -u`, `git fetch`, `git gc --auto`, `git maintenance run` and a GUI client's fetch against it, and diff the snapshots. For information: it changes no work item now that W5 only adds the way on, but it says how often exit 4 still stops the user's own git work.
   Open: for information only; it changes no work item, so it isn't run now.

## Risks and rollback

- A dependency pause adds a step for repos that don't need it, such as one whose `pyproject.toml` lists no dependencies. The question offers to carry on.
- Each item reverts on its own; none changes a file format another reads.

## Open questions

- Should `/implement` offer to run the repo's install command itself, in the user's session, outside any sandbox? This part leaves it to the user.