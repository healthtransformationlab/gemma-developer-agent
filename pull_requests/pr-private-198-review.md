---
pr: 198
branch: docs/197-nov27-learnings
title: "000 DOCS2: November 27 learnings (findings 29, 30) and the final-pick question"
author: jcbowyer
reviewed_at: 2026-11-28
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; every number traced to the submissions list, the notebook table, E21/E22 or the package files)
verdict: approve
---

# PR Review: November 27 learnings and the final-pick question

## Summary

Closes #197. Two findings and one open question move from chat into the records. Approve.

## Checks

- **Every number has a source:**
  - our five E4B scores come from Kaggle's submissions list;
  - other teams' draws come from `analysis/e4b_public_notebooks.csv` rows, as their authors reported them;
  - E21's 15,710, 5,124 and 17 of 23 come from the run's traces;
  - the package caps were read from each `configs/sampling.yaml` (8,192 for every E4B package, 12,288 for both 31B
    ones).
- **A correction was made before commit:** the first draft said E4B entries range from 0.03 to 0.08. The notebook
  table shows structural changes at 0.01 and a diagnostic bundle at 0.01, so the finding now says none is above 0.08
  and gives the full range.
- **No rule change:** the final-pick paragraph lays out ADR 0005 and the alternative without choosing between them.
  It says a medal carries no prize money and that the main prizes are out of reach either way. The decision stays
  with the owner.
- **Claims match their evidence:** finding 29's implication (read picks by mean) follows from the band and the
  repeat draws, and finding 30's rule is checked against every package.
- **Full suite:** 549 passed, 9 skipped.

## Verdict

approve
