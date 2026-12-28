# A worked example: the mind-map index

[Back to the README](../../README.md)

[The mind-map index](../notes.md#view-the-notes-as-a-mind-map), which draws your notes by topic, went
through all six stages on 2026-09-27. Each step names what the checks caught.

1. **Capture.** No idea note: the question went straight to `/research`.
2. **Research.** The note compared four ways to map the notes and recommended a generated Markmap
   outline. The verifier checked a sample of its claims, 14 of 37, and confirmed them all. The
   claim that Markmap draws an outline as a mind map wasn't in the sample; the spike confirmed it.
3. **Plan.** [The spec](../specs/2026-09-27-notes-mindmap-index.md) has seven work items. The
   spec-verifier found that one expected 37 idea notes when there were 40. The cold review found
   eight problems. One was a check that would pass without testing anything, because it called a
   script by a name the shell couldn't find. Both are in
   [its record](../specs/records/2026-09-27-notes-mindmap-index-record.md).
4. **Spike.** A prototype over the real notes showed that two levels of topics stay easy to read:
   5 areas, and at most 7 notes under any heading
   ([results](../specs/spikes/2026-09-27-notes-mindmap-index-results.md)).
5. **Implement.** One commit per work item, W1 first. Two of them changed only `~/notes`, so they
   were committed there. Running `/research` for real found a counting bug the tests had missed.
6. **Close out.** `/spec done` wrote seven lines in the record on where the implementation left the
   plan, and marked the spec done.

Two things to take from it. Checking part of a note leaves part unchecked: the claim that mattered
most was missed, and a spike settled it. The verifier now starts with the claims the recommendation
can't do without, wherever the note makes them. And each check found something a different one
couldn't: a wrong count, a test that tested nothing, and a bug only a real run showed.
