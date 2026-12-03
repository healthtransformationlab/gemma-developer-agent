# Decision records

A decision record (ADR) says what we decided, why, and what would make us revisit it. Action items say what
still has to be done. They are kept apart: a decision lives in `docs/adr/NNNN-slug.md` (numbered, never
renumbered, superseded by a later ADR rather than rewritten); an action item is a GitHub issue labelled
`action-item`, closed when the work merges. An issue may ask for a decision to be made or written down; the
decision goes in an ADR and the issue is closed by the PR that adds it. Copy `template.md` to the next number.

## Index

- [0001](0001-freeze-the-submitted-paper.md): The paper as submitted is a tag, a release and a branch at one commit
- [0002](0002-stack-changes-for-the-final-candidates.md): the remaining slots go to stacked final candidates, not one change at a time
- [0003](0003-final-31b-entry-must-finish-twice.md): a final 31B entry must have finished on the leaderboard twice
- [0004](0004-accept-by-mechanism-stack-final.md): accept changes by mechanism, stack them into one final candidate
- [0005](0005-both-final-picks-are-e4b.md): both final picks are E4B entries, chosen by mean
