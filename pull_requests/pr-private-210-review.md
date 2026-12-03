---
pr: 210
branch: docs/209-main-writeup-draft
title: "000 DOCS: main-competition write-up draft"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: the authoring session; no second reviewer
verdict: approve-with-nits
---

# Private PR 210 review: main-competition write-up draft

Closes #209. One new file, `paper/kaggle-main-writeup.md`. No code, no agent package change.

## Findings

Nothing blocking.

- **Numbers:** each is in `docs/findings.md`, `analysis/ideas.csv`, `docs/experiments.md` or
  `analysis/leaderboard_entry.csv` at `be2f2f9`. They were copied by hand, not checked by a test.
- **Nit:** refs 59083457 (0.05) and 59188520 (0.12) are left out of the entries table; the entries they belong to
  were not found in the docs read.
- **Nit:** two other teams' published configs are described without names or links.
- **Not checked:** whether the Writeup form is still open, or required. The file is a draft; the owner publishes it.
- **Checks:** `pytest -q tests`: 553 passed, 10 skipped.
