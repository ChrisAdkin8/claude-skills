# Your notes folder

What's in `~/notes`, how to change the templates without breaking anything, and how to view your
notes as a mind map. [Set it up](../README.md#set-up-notes) first. The folder can't be moved yet.

## What's in it

| Path | What it is | Needed by |
|---|---|---|
| `CLAUDE.md` | your rules for tags, topics and the block at the top of each note | `/research` |
| `templates/idea.md` | the layout of an idea note | `/idea`, `/research ideas` |
| `templates/research.md` | the layout of a research note | `/research` |
| `templates/research-ideas.md` | the layout of a ranked list of ideas | `/research ideas` |
| `projects/mindshare/attention-evidence.md` | past launches and the attention each got, which `/research ideas` ranks against and adds to | `/research ideas` |
| `decisions/` | optional: notes you write by hand to record a choice the research left open; `/spec` follows an `accepted` one over the research's recommendation | |
| `index.md` | every note by topic; made by `/research`, so don't edit it | |

`/idea` and `/research` name any file they need and can't find, and stop. The copies in
[`notes-starter/`](../notes-starter/) are the starting point for all of them. `/cold-review` and
`/implement` work without the folder.

## Changing a template

Reword, reorder or add sections as you like. [`check-note.py`](../skills/research/scripts/check-note.py)
checks every research note, so keep to these rules in the two research templates:

- **Keep the headings it needs,** spelt as they are. You may add to one after a colon or a comma
  (`## Next step: the spike`), but not in brackets.

  | Kind of note | Headings it must have |
  |---|---|
  | quick | Bottom line, The question, Findings, Sources |
  | full | those, and Counter-evidence (under Findings), Options, Recommendation, Next step |
  | ideas | Bottom line, The question, Findings with Prior art, Attention evidence and Counter-evidence under it, Shortlist, Recommendation, Next step, Sources, Candidate pool |

- **Keep `title`, `created`, `status`, `question` and `topic`** in the block at the top. A note
  without one fails.
- **Write each prompt as `{{what goes here}}`.** A note with one left in fails, so a half-filled note
  can't pass. Don't add standing sentences that every note should keep: the check takes any template
  line over 20 characters, other than a heading or a table, for a prompt nobody replaced.
- **Number the sources** `1.`, `2.` and so on. Bullets don't count.
- **Put nothing after `## Sources`** except `## Candidate pool` in the ideas template. `/research`
  adds `## Verification` itself.

## View the notes as a mind map

Every research note has a `topic`, such as `kubernetes` or `claude-code/research-skill`: an area,
and optionally a sub-area under it. At the end of each run, `/research` rebuilds `~/notes/index.md`
from these topics. It's a nested outline: topics are headings, research notes are links under
them, and each idea or decision note sits under the research note it names. A note with no topic,
or that names no research note (a new `/idea`, say), goes under a heading called Unfiled. A mind
map draws that outline as a tree of bubbles branching out from the middle.

There are three ways to view it, easiest first:

1. **In VS Code.** The links open your notes.
   1. Install the [Markmap](https://marketplace.visualstudio.com/items?itemName=gera2ld.markmap-vscode)
      extension, by gera2ld.
   2. Open `~/notes/index.md`.
   3. Click the Markmap icon at the top right of the editor, or run **Markmap: Open as markmap**
      from the Command Palette (Cmd+Shift+P).

   The map opens beside the file, showing the first two levels. Click a bubble to open or close
   its branch, and click a note's title to open that note.
2. **In a web browser, as a single file:**

   ```
   npx markmap-cli --offline -o /tmp/notes-map.html ~/notes/index.md
   ```

   This draws the map into one web page and opens it. `npx` runs the tool without installing it
   for good, and saving to `/tmp` keeps an extra file out of your notes repo. It needs Node.js. Links
   to notes won't open from this page, because it isn't in your notes folder.
3. **Without Markmap.** Open `~/notes/index.md` in any markdown viewer, such as GitHub, Obsidian or
   VS Code's normal preview. It shows the same tree as an indented list.

Only `/research` rebuilds the index. To do it by hand, for example after `/idea` adds a note, run the script from the
installed plugin. The plugin's folder changes with each update, so the first line looks it up in
Claude Code's record of installed plugins, and the second runs the script from there:

```
plugin=$(python3 -c 'import json, sys; print(json.load(sys.stdin)["plugins"]["checked-plans@checked-plans"][0]["installPath"])' < ~/.claude/plugins/installed_plugins.json)
python3 "$plugin/skills/research/scripts/build-index.py" ~/notes
```

From a clone, run `skills/research/scripts/build-index.py ~/notes` instead. Don't edit `index.md`
itself: the next rebuild overwrites it.
