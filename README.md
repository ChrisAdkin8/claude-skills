# claude-skills

Claude Code commands that turn an idea into a checked plan for changing your code. Claude
researches the idea and writes the plan. Then separate agents check both, before anyone writes a
line of code.

Each claim in the research cites a source, and each claim in the plan cites the lines of code it
rests on. The checkers are fresh Claude sessions that never saw your conversation, so they check
what was written, not what was meant.

**Is it for you?** It's for people who use Claude Code most days and want a plan checked before
code gets written. It needs a Mac, and it costs money or plan usage: a quick research note comes to
about $0.50 to $1.05 in all, and every agent run has a cap ([costs](docs/costs.md)).

[See what you get](#see-what-you-get) · [Try it](#try-it) ·
[How it works](#from-idea-to-merged-change) · [Safety](#safety-and-cost) ·
[All the docs](#documentation)

## The five commands

| Command | What it does |
|---|---|
| `/idea <description>` | Saves an idea as a note. |
| `/research <question or idea note>` | Researches it and writes a note that cites a source for each claim. An agent checks the claims that matter most. |
| `/spec <research note>` | Writes a plan, called a *spec*, into the repo the change touches. Agents check it. |
| `/cold-review <markdown file>` | Gives any document the same independent review a spec gets. |
| `/implement <spec>` | Implements a reviewed spec, test first, on a branch of its own. A sandboxed checker re-runs each work item's test. |

Most have more than one mode, such as `/research quick` and `/spec finish`:
[the command reference](docs/commands.md) lists them all.

Notes live in `~/notes`, and specs live in the repo they describe. Only `/implement` writes code,
and only on its own branch, in a separate copy of the repo called a *worktree*.

## See what you get

[A quick research note](docs/examples/research-quick-note.md), exactly as `/research quick` left
it. It asks which licence the `pyarrow` package has, and answers in its first line:

> pyarrow is released under the Apache License 2.0 (`Apache-2.0`). The latest stable version on PyPI
> is 27.0.0, uploaded on 2026-12-21.

A second agent then opened the sources and checked eight claims. Seven held. One was wrong, so it
was corrected, and the note says so:

| Claim | Verdict | What settled it |
|---|---|---|
| The latest stable version on PyPI is 27.0.0 | CONFIRMED | `"version":"27.0.0"` |
| What Apache 2.0 asks of anyone passing the package on | WRONG, corrected | the licence's own section 4 |

For a whole change, from research to finished code, read
[the worked example](docs/examples/mind-map-index.md).

## The workflow at a glance

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/workflow-narrow-dark.png">
  <img src="docs/workflow-narrow.png" alt="Workflow diagram. Six stages run in order: Capture with /idea, Research with /research, Plan with
/spec, Spike with /spec spike, Implement with /implement, and Close out
with /spec done. Under each command, a line says whether the stage's work runs in your session or in
a session of its own, which the picture calls a subagent: Research, Spike and Implement use one.
Research also rebuilds the notes index; a research-verifier checks its key claims, and check-spec.py, a spec-verifier and a cold-reviewer
check the spec. /spec quick skips the review and spikes, a spec edited after its review gets a delta
review before Implement, and research proved wrong loops back to update the note. A band shows
/cold-review's five steps for any markdown document, and another shows how every agent is contained:
its own headless session, an OS sandbox, a guard hook and cost caps.">
</picture>

Full size, easier to read on a phone: [light](docs/workflow.png) or
[dark](docs/workflow-dark.png). It follows one change from idea to merged code, top to bottom.
Purple boxes are the agents and scripts that check the work, the pink box is a check that runs only
if the spec was edited after its review, and dashed lines are shortcuts and loops. Where it says
*subagent*, it means one of this plugin's agents: a separate Claude session that hasn't seen your
conversation, not one of Claude Code's built-in subagents.

## Try it

Four steps: check the requirements, install, set up `~/notes`, and run something small.

### Requirements

- **A Mac.** `/implement` stops on anything else, and the other commands haven't been tried
  elsewhere ([Linux notes](docs/containment.md#on-linux)).
- **Claude Code 2.1.277 or later**, last tested on 2.1.358. `claude --version` prints yours. The
  commands refuse to start an agent on an older version, because its sandbox isn't safe enough.
- **A Claude account** (Pro, Max, Team or Enterprise), or an Anthropic API key if you choose to
  [pay that way](docs/costs.md#who-pays).
- **`git` and `python3`.**
- **Your code in git repos under `~/code`**, such as `~/code/my-app`. `/spec` and `/implement` work
  only on a repo there, and stop anywhere else.
- **Optional:** `gh` (logged in) and `jq`, to check how well maintained an open-source project is;
  `gcloud` (logged in), for Google Cloud prices; `uv`, which some spikes use; and Node.js, to view
  your notes as a mind map in a browser. Without the first three, the research marks what it
  couldn't check *(unverified)*.

### Install

Inside Claude Code, add this repo as a *marketplace* (a catalogue of plugins), then install the
plugin, which is called `checked-plans`:

```
/plugin marketplace add ChrisAdkin8/claude-skills
/plugin install checked-plans@checked-plans
```

Start a new session, or run `/reload-plugins`. The commands are named `/checked-plans:idea`,
`/checked-plans:research` and so on. The short names, `/idea` and `/research`, work too while no
other skill has the name, and these docs use them.

Used an earlier version, or want to update? See [Updating](docs/upgrading.md).

### Set up `~/notes`

The commands keep their notes in `~/notes`, which must be a git repo because they commit to it.
This copies in [starter files](notes-starter/) and makes the first commit. Run it in a terminal,
outside Claude Code. It never overwrites a file you already have. If you already keep work in
`~/notes`, commit it first, so it doesn't end up in the same commit.

```
plugin=$(python3 -c 'import json, sys; print(json.load(sys.stdin)["plugins"]["checked-plans@checked-plans"][0]["installPath"])' < ~/.claude/plugins/installed_plugins.json)
mkdir -p ~/notes/ideas ~/notes/research
cp -Rn "$plugin/notes-starter/." ~/notes/
git -C ~/notes init
git -C ~/notes add CLAUDE.md templates projects
git -C ~/notes commit -m "notes: starter files"
```

The first line finds the installed plugin's folder. From a clone, use `plugin=<path to the clone>`
instead. The starter files work as they are; [Your notes folder](docs/notes.md) says how to change
them safely.

**Optional: protect your own sessions too.** The agents can't read your credentials, but your own
Claude Code sessions still can. To stop them, copy the `permissions.deny` list from
[`hooks/user-deny.json`](hooks/user-deny.json) into `permissions.deny` in
`~/.claude/settings.json`. Know what it costs first: Claude can then no longer read anything in
`~/.config`, your shell history, or files such as `~/.npmrc`, even when you ask it to.

### Your first run

Start `claude` in any folder and try these in order. Each one shows that a bit more of the setup
works.

1. **`/idea A mind map of my notes`.** No agents, so it costs only your usual Claude use. You
   should get a new note in `~/notes/ideas/`, committed to the notes repo.
2. **`/research quick What licence is the pyarrow package released under?`.** Takes a few minutes and
   runs two paid agents: one researches, the other checks. You should get a short note in
   `~/notes/research/`, like [the example](docs/examples/research-quick-note.md), with a
   `## Verification` section at the end, and a rebuilt `~/notes/index.md`.
3. **`/spec quick <a small change you want>`**, from inside a git repo under `~/code`. Runs one paid
   agent. You should get a spec in that repo's `docs/specs/`, with a record of its checks in
   `docs/specs/records/`. If the repo already keeps its specs somewhere else, it goes there, and
   `/spec` asks before each edit.

If something stops, [Troubleshooting](docs/troubleshooting.md) lists the messages and what to do.

## From idea to merged change

The six stages match the diagram.

1. **Capture: `/idea <description>`** saves a note in `~/notes/ideas`.
2. **Research: `/research <question or idea note>`** writes a note to `~/notes/research`, citing a
   source for each claim. A `research-verifier` agent then opens the sources and checks up to 20
   claims, or 10 in a quick note, starting with those the conclusion rests on. The note's
   `## Verification` table shows each verdict and what settled it.
3. **Plan: `/spec <research note>`** writes a spec into the repo the change touches, split into work
   items. Each says what to change and how you'll know it's done, and points at the code it relies
   on as `path:line`. Three checks follow:
   - **A script,** `check-spec.py`, checks that every `path:line` points at lines that existed when
     the spec was written, that each work item says how you'll see it's done, and that no secrets or
     unfilled template text were left in.
   - **A `spec-verifier` agent** checks every citation, number and borrowed claim.
   - **A `cold-reviewer` agent** gives the spec a *cold review*: one hard, sceptical read by an
     agent that has seen none of the conversation behind it.

   What they found is kept in the spec's *record*, a file in a `records/` folder beside the spec, so
   the spec itself stays clean.
4. **Spike: `/spec spike <spec>`**, or offered at the end of `/spec`. A *spike* is a short
   experiment that answers a question reading the code can't settle. It runs in a scratch copy of
   the code, in a sandbox and under a cost cap, and `/spec` updates the spec with the answer.
5. **Implement: `/implement <spec>`**, once the spec is `reviewed` and committed. An *implementer*
   agent works through the work items in order in a worktree on its own branch, each test first and
   in its own commit. A sandboxed checker then re-runs each work item's test. If the repo needs
   downloaded dependencies, `/implement` asks before spending anything, because neither agent has a
   network.
6. **Close out: `/spec done <spec>`**, run on the spec in `/implement`'s worktree, notes where the
   implementation left the plan, marks the spec done, and points out any research it proved wrong.

### After /implement

`/implement` never merges, pushes or removes anything. Its report ends with the commands for you to
run, with the real paths filled in:

1. Review the branch with `git log` and `git diff`.
2. Run `/spec done` on the spec in the worktree, then commit what it changed there.
3. Merge the branch from your main checkout, your repo's way or with `git merge --no-ff`.
4. Remove the worktree with `git worktree remove`, then the branch with `git branch -d`.
5. Optionally, delete the run's files, which it names. Keep the cost ledger, so the spec's cap keeps
   counting.

### Smaller changes, and changing your mind

- **For a small change whose approach is settled,** `/spec quick` skips the cold review and spikes.
  `/spec finish <spec>` adds the review later.
- **You may edit a spec after its review.** Then run `/cold-review <spec>` for a *delta review*, one
  follow-up of only what changed. It drafts the record's `Not reviewed:` lines, one per change, for
  you to confirm. `/implement` won't start on changes to the plan that nobody has reviewed.

## Cold review of any document

`/cold-review <markdown file>` hands a runbook, README, design doc or note to an agent that has never
seen it. The agent only reads, and checks what it can against the files the document points at. You
pick which findings get fixed.

Each document gets one full review and one delta review of what changed since, and no more. A
reviewer asked to find gaps finds some whether or not any exist, so round after round makes the
writing defensive. [More on what the reviewer is told](docs/commands.md#cold-review).

## Safety and cost

Every agent runs as its own session, with no one at the keyboard. Two layers limit what most of them
can do:

- **A sandbox,** built into Claude Code and enforced by the operating system. It stops the agent's
  shell commands reading credentials, writing to your code, notes or settings, or reaching websites
  that aren't on an allowed list.
- **A guard,** a script that checks each action before it runs and can refuse it.

**These limits have edges, and you should know them before running anything:**

- A few things run outside the sandbox. Nothing at all checks one of them, the researcher's AWS and
  Terraform documentation servers.
- `/implement`'s implementer has to edit and commit your code, so it has a sandbox of its own, with
  no network, and the guard doesn't check it. Your own Claude Code hooks still run outside that
  sandbox. Use it only on your own repos and on specs you've reviewed.

[How the agents are contained](docs/containment.md) has the full list.

**Cost.** Each agent run is capped at $5, or $10 for the researcher. The implementer is capped at
$20 a spec, across all its runs, and each of its up to two checker runs at $5 more. Runs use your
Claude account, not an API key, unless you say otherwise. [What things cost](docs/costs.md) has
typical figures and how to change the caps.

## Documentation

| To… | Read |
|---|---|
| look up a command, a mode, a status or a word | [Command reference](docs/commands.md) |
| get going again when something stops | [Troubleshooting](docs/troubleshooting.md) |
| see typical costs, change a cap or choose who pays | [What things cost](docs/costs.md) |
| change the templates, or view your notes as a mind map | [Your notes folder](docs/notes.md) |
| see real output | [A quick note](docs/examples/research-quick-note.md) and [a whole change](docs/examples/mind-map-index.md) |
| know exactly what the agents can reach | [How the agents are contained](docs/containment.md) |
| update, or move from an old install | [Updating](docs/upgrading.md) |
| see what changed | [Changelog](CHANGELOG.md) |
| work on this repo | [Repo guide](docs/repo-guide.md), and [`CLAUDE.md`](CLAUDE.md) for the rules |

Two pieces of background: [Could a cheaper model check claims first?](docs/checker-models.md) and
[Anti-slop practice](docs/anti-slop-practice.md), on keeping agent-written code lean.

## Licence

MIT. See [`LICENSE`](LICENSE).
