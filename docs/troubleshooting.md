# Troubleshooting

Find what you see, then what to do. [Back to the README](../README.md)

## Carrying on after a stop

Nothing is lost if a session ends, crashes or hits a limit. Type:

| You were running | Type |
|---|---|
| `/research` | `/research finish <note>`, if the note was written; otherwise start again |
| `/spec` | `/spec finish <spec>` |
| `/spec spike` | `/spec spike <spec>` |
| `/cold-review` | the same command again |
| `/implement` | the same command again: it carries on from the last finished work item |

## Setup

| You see | Why | Do this |
|---|---|---|
| Unknown command, for `/research` or another | the plugin isn't loaded, or another skill has the name | run `/reload-plugins` or start a new session, and try `/checked-plans:research` |
| A missing file in `~/notes` | the notes folder isn't set up | run [the setup commands](../README.md#set-up-notes) again; they never overwrite your files |
| `needs Claude Code 2.1.277 or later` | the agents' sandbox isn't safe on older versions | run `claude update` |
| `exit 5: the run found no Claude account to use` | the agents run as sessions of their own, and yours isn't signed in for them | run `/login` in Claude Code; [other ways to pay](costs.md#who-pays) |
| `this run uses your Claude account, not ANTHROPIC_API_KEY` | not an error | nothing, unless you want to [bill the key](costs.md#who-pays) |
| It asks for a repo under `~/code`, and stops | `/spec` and `/implement` work only there | move or clone the repo there |
| `couldn't find the per-user temp dir` | you're not on a Mac, which `/implement` needs | use a Mac |

## Permission prompts

Each command approves its own steps in advance, but only when Claude writes them exactly as expected.
Now and then it writes one another way, and Claude Code asks you. Read the command. If it only reads
files, or works on the note or spec you asked about, it's safe to allow. If you refuse, the command
usually finds another way or says what it couldn't do.

## Research notes

| You see | Why | Do this |
|---|---|---|
| The note ended as `draft` | its conclusion didn't hold, or a check still fails | read the report's reason, fix the note or ask a sharper question, then `/research finish <note>` |
| *(unverified)* on a claim | no source could be opened that settles it | check it yourself, then remove the mark and run `/research finish <note>` |
| `check-note.py` lists `FAIL` lines about headings or template text | a template breaks one of [the rules](notes.md#changing-a-template) | fix the template, then the note |
| `sources a reader can't go back to` | a source has no link, command, file or search | add one |
| `gh isn't logged in`, or project health is unverified | the `gh` tool isn't set up | `gh auth login`, then `/research finish <note>` |
| A note under `Unfiled` in the index | it has no topic, or an idea names no research note | give it a `topic`, or add the research note's `~/notes/…` path to its `related` |

## `/implement` won't start

It checks everything before it spends anything. In order:

| It says | Do this |
|---|---|
| the spec, record or spike results aren't committed | commit them, and run it again |
| the spec isn't `reviewed` | run `/spec finish <spec>`; once its checks pass and you've dealt with the review, set `status: reviewed` and commit |
| `check-spec.py` fails | fix what it lists; `/spec finish <spec>` helps |
| cited code has changed (`DRIFT:`) | `/spec finish <spec>` re-reads the code; then commit the spec |
| your settings file `could widen the implementer's sandbox` | remove the setting it names from `~/.claude/settings.json` while you use `/implement` |
| the calls `have spent` the cap | [raise `IMPLEMENT_MAX_USD`](costs.md#caps), or correct a call charged too much as the message says |
| the plan changed after its review | `/cold-review <spec>`, which drafts the missing lines for you to confirm |
| `the gate can't see the spec's history` | `git fetch --unshallow`, and run it again |
| the repo needs dependencies | choose to pause, install them in the worktree it prints, then tell it you're done |

## `/implement` stopped partway

| You see | Why | Do this |
|---|---|---|
| A question | the spec leaves something open | answer it; it carries on |
| Exit 4, naming git files | the repo's git settings or hooks changed during the run | **don't run git in that repo yet.** If you made the change yourself, check it, then run `/implement` again. If not, look at each file it names first: git can run programs those files name |
| Exit 4, naming the ledger | something wrote to the cost ledger, which the sandbox should prevent | don't run git there, and don't trust that run's work; look at the ledger and the branch first |
| Exit 6 | the run was interrupted | run `/implement` again |
| `CANNOT-RUN` on a test | the checker has no network or installed dependencies | run that test yourself in the worktree before you merge |
| `Implementation holds: no` | a test failed, or the code doesn't match the plan | read the failing rows in the spec's record; run `/implement` again, or fix it by hand on the branch |

## Looking deeper

Each agent run leaves its files behind. `reply.md` is what the agent said, `run.err` is what went
wrong, and `run.json` has the cost.

| Command | Folder |
|---|---|
| `/research`, `/spec`, `/cold-review` | `~/.cache/agent-runs/` |
| `/implement`'s implementer | `~/.cache/implement-runs/` |
| `/implement`'s checker | `~/.cache/implement-verify/` |

A run that hit its cap says so in `run.json`, as a `subtype` that starts with `error_max`. If you
raise a cap, [set it](costs.md#where-to-set-these) and carry on as above.

Still stuck? [Open an issue](https://github.com/ChrisAdkin8/claude-skills/issues) with the message and
your `claude --version`. Take out anything private first: these files hold your notes and code.
