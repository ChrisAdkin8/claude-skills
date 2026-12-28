# Command reference

Every command and mode, what the statuses and verdicts mean, and a [glossary](#glossary).
[Back to the README](../README.md)

If another skill has the same short name, type the full one: `/checked-plans:research` for
`/research`, and so on. `/idea` can also start by itself when you ask Claude to jot something down.
The rest start only when you type them, because they launch paid agents.

## `/idea`

| Type | To |
|---|---|
| `/idea <description>` | save an idea as a note in `~/notes/ideas`, and commit it |

It files what you said and doesn't develop it. If a similar note exists, it offers to add to that
one.

## `/research`

| Type | To | Length, at most | Claims checked |
|---|---|---|---|
| `/research <question>` | research a question that ends in a decision, with options and a recommendation | 1,500 words | 20 |
| `/research quick <question>` | get a narrow fact: a limit, a price, a version | 600 words | 10 |
| `/research ideas <question>` | get a ranked shortlist of things to build or write, from at least 20 candidates | 2,400 words, not counting the candidates | 20, and a search for prior art |
| `/research finish <note>` | check a note again: after a session ended early, or after you edited it | | the same, plus any claim you name |

- **It may choose for you.** Plain `/research` picks quick for a narrow factual question, and ideas
  if you ask what to build or for a ranking. It tells you when it does.
- **Start from an idea** by giving the idea note's path instead of a question.
- **To check particular claims,** quote them: `/research finish <note> "costs $20 a month"`.
- **Claims checked** is a target. The verifier takes the ones the conclusion rests on first, however
  many there are, and checks every claim in a shorter note. A note that was only partly checked says
  how many claims it has.
- **If you already have a note on the subject,** it asks whether to update it, write another beside
  it, or replace it, which marks the old one `outdated`.
- **`/research ideas` ranks by attention**, such as stars and upvotes, unless you name something
  else to rank by. It files the top three as idea notes.

### What the verdicts mean

The `## Verification` table at the end of a note has a row for each claim checked.

| Verdict | The source… | What happens to the claim |
|---|---|---|
| `CONFIRMED` | says it | nothing |
| `MISCITED` | doesn't say it, but another one does | the citation is changed |
| `WRONG` | says something different | it's corrected |
| `UNSUPPORTED` | doesn't say it, and none was found that does | it's softened or marked *(unverified)* |
| `UNREACHABLE` | couldn't be opened | it's marked *(unverified)* |

A wrong claim that changes the conclusion gets the note rewritten and checked again.

### What a note's status means

| Status | Means |
|---|---|
| `final` | the conclusion was checked and holds, and every problem found was dealt with |
| `draft` | not checked yet, or the conclusion didn't hold; the report says which |
| `outdated` | replaced, or no longer true; `/spec` won't use it |

*(inferred)* marks something reasoned rather than sourced.

## `/spec`

| Type | To |
|---|---|
| `/spec <research note>` | write a spec from a note's recommendation, in the repo you're in |
| `/spec <research note> <direction>` | narrow it, such as "option B" or "phase 1" |
| `/spec <description>` | write one with no research behind it |
| `/spec quick <note or description>` | write a small one: three work items at most, no cold review or spikes |
| `/spec finish <spec>` | carry on after a session ended early, your own edits, or a quick spec; or update it when the code has moved |
| `/spec spike <spec>` | run its experiments |
| `/spec done <spec>` | close it once it's built |

Run it from inside a git repo under `~/code`.

### What a spec's status means

| Status | Means |
|---|---|
| `draft` | not ready: checks or review still to do |
| `reviewed` | ready for `/implement` |
| `in-progress` | being built, or built with checks still to pass |
| `done` | built, and its checks pass |
| `superseded` | another spec replaced it |

## `/cold-review`

| Type | To |
|---|---|
| `/cold-review <file>` | review a markdown file |
| `/cold-review prompt <file>` | write the reviewer's instructions, for you to run yourself in a new session |

- **What it does first.** It works out what kind of document it is and what its reader needs to do
  with it, and writes the reviewer's instructions from that.
- **The reviewer gets pointers, not opinions:** where to look (the repo, the entry points, the rules
  files), never what the author thinks is weak or why it was written that way. A reviewer handed the
  author's framing checks the framing, not the document.
- **It only reads.** Where only running a command would settle a claim, it says so rather than
  guessing the result.
- **You pick which findings get fixed,** and it asks before saving the review in the document's
  record. A spec's review is saved without asking, because the spec's checks read it.
- **One full review, then one delta review** of what changed since. After that it reviews nothing
  more.

## `/implement`

| Type | To |
|---|---|
| `/implement <spec>` | build a reviewed spec on its own branch |
| `/implement <spec>` again | carry on after a stop or a question, from the last finished work item |

- **Before it spends anything,** it checks that the spec, its record and its spike results are
  committed, that the spec is `reviewed` and passes its checks, that no code it cites has changed,
  and that nothing in your settings would weaken the sandbox.
- **If you won't be there to answer questions,** say so when you start it. It then stops and reports
  a question instead of waiting.
- **Results.** The checker marks each work item's test `PASS`, `FAIL` or `CANNOT-RUN`. For one it
  couldn't run, the implementer runs it instead, and the report says that only the implementer
  checked it.

## Glossary

| Word | Means |
|---|---|
| agent | a separate Claude session a command starts, which hasn't seen your conversation |
| cold review | one hard, sceptical read of a document by an agent that hasn't seen it before |
| delta review | one follow-up review of only what changed since the full one |
| Done when | the test in a work item that says how you'll see it's finished |
| drift | code a spec cites that has changed since the spec was written |
| guard | the script that checks each thing an agent tries to do, and can refuse it |
| headless | running with no one at the keyboard |
| implementer | the agent that writes the code |
| ledger | the file that adds up what a spec's implementer has spent |
| prior art | something that already does what an idea would do |
| read-at | the commit a spec was written against |
| record | the file beside a document that keeps its checks and reviews |
| sandbox | limits the operating system puts on what a command can read, write and reach |
| spec | the plan for a change, split into work items |
| spike | a short experiment that answers a question reading the code can't |
| verifier | an agent that checks claims against their sources, or against the code |
| work item | one step of a spec, written W1, W2 and so on |
| worktree | a second copy of a repo's files on another branch, sharing its history |
