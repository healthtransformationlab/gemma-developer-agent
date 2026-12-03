---
pr: 213
branch: docs/212-paper-track-ideas
title: "000 DOCS: record the ideas read from the Paper Track write-ups"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: the authoring session; no second reviewer
verdict: approve-with-nits
---

# PR 213 review: ideas read from the Paper Track write-ups

Closes #212. One new table, `analysis/paper_track_ideas.csv` (2,079 rows from 337 write-ups). No code.

## Findings

Nothing blocking.

- **What the rows are:** helper agents' one-sentence summaries of what each write-up tested, with the authors' own
  figures. The write-ups' text is not copied.
- **Nit:** the readers' categories and directions were not checked by a second pass, so a row can be wrong.
- **Nit:** 279 of the 1,486 write-ups were not fetched, and write-ups that don't use the harness were not read.
- **Nit:** the fetch and split scripts are not in the repository.
- **Checks:** `pytest -q tests`: 553 passed, 10 skipped in 6.90s.
