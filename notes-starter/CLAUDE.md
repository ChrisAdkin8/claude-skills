# Notes conventions

How the notes in this folder are written. The `/idea` and `/research` commands, and the agents they
start, read this file first. Change anything here to suit you, except the parts marked *checked*,
which `check-note.py` enforces.

## Folders

| Folder | What's in it |
|---|---|
| `ideas/` | one note per idea, from `/idea` |
| `research/` | one note per question, from `/research` |
| `decisions/` | optional: notes you write by hand to record a choice research left open |
| `templates/` | the layout each new note starts from |
| `projects/mindshare/` | the evidence `/research ideas` ranks ideas against |
| `index.md` | every note by topic; generated, so don't edit it |

Name a note `YYYY-MM-DD-short-slug.md`.

## Frontmatter

The block between the `---` lines at the top of a note.

| Key | Notes | Value |
|---|---|---|
| `title` | all; *checked* in research | a few plain words |
| `created` | all; *checked* in research | `YYYY-MM-DD` |
| `status` | all; *checked* in research | see Status |
| `question` | research; *checked* | the question the note answers |
| `topic` | research; *checked* | see Topics |
| `depth` | research; *checked* | `quick`, `full` or `ideas`; `full` if left out |
| `tags` | all | see Tags |
| `related` | all; *checked* in research | paths to related notes and repos, starting with `~/`; each must exist |

## Status

- **Ideas:** `seed` (new), `exploring` (researched), `adopted` (has a spec), `parked`, `dropped`.
- **Research** (*checked*): `draft`, `final` (its conclusion was verified), `outdated`.
- **Decisions:** `proposed`, `accepted`.

## Tags

One to four, lowercase and hyphenated, such as `[kubernetes, cost]`. Reuse a tag before adding one.

## Topics

A research note has one `topic`: an area, such as `kubernetes`, or an area and a sub-area, such as
`kubernetes/networking`. Lowercase and hyphenated (*checked*). Reuse one where it fits. This lists
the topics in use:

```
grep -rh --include='*.md' --exclude='.*' '^topic:' ~/notes/research | sed 's/^topic: *//; s/ *#.*//' | sort | uniq -c | sort -rn
```

## Sources

In a research note (*checked*):

- `## Sources` is a numbered list, `1.`, `2.` and so on, and the text cites it as `[1]`.
- Each source has a link, the exact command, a file path, or the search and its query.
- Only `## Verification` may come after it, or `## Candidate pool` first in an ideas note.
