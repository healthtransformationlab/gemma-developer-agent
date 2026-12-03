---
pr: 206
branch: chore/187-001-scout-20261130
title: "001 CHORE1: scout reading of 2026-11-30"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran .claude/review-rubric.md itself; the three flagged notebooks read as text, never run)
verdict: approve
---

# PR Review: scout reading of 2026-11-30

## Summary

Refs #187. It records the daily scout reading: two leaderboard-line rows, 16 notebook rows, one proposed lead with its
steering row, and two of our entries' scores from Kaggle's list. Every number was written by the scout or the entry
tool. Approve.

## Scope of Change

- Files changed: 5 (+22 / -1), all under `analysis/`.
- Commit: `001 CHORE1: scout reading of 2026-11-30`.
- Range reviewed: `main..chore/187-001-scout-20261130`.

## Checks

- **Numbers come from a run.** The line rows are the scan's own output (main board at 2026-11-30T15:23Z: top 0.24,
  line 0.20, us 0.17 at rank 3,281 of 7,118; small board from the host's output of 2026-11-28: top 0.12, line 0.08,
  us 0.06 at rank 676 of 1,650). The two entry scores (59019104 at 0.01, 59083457 at 0.05) match Kaggle's submissions
  list read the same hour.
- **The lead was checked before being believed.** The proposed lead and the two other flagged notebooks were pulled
  into their own untrusted folders and read as text. None of the three claims is the notebook's own score:
  - `evgendvorkin/gemma-4-httpx-19-24-24-24` states its own public score as 0.17 and calls the 0.22 results
    "reference points, not my measured score";
  - `flexonafft/gemma-4-budget-aware-short-prompt` quotes 0.18 for its base submission and says this version was not
    scored;
  - `dheerajpiduru/what-moved-the-score-and-what-didn-t-e4b-31b` quotes another notebook's title; its own 31B entry
    scored 0.20, 0.17 and 0.12.
  The PR says so, and the lead keeps `rounds_left_count` 0.
- **Rows are written, not edited.** The scout appended them; no row was changed by hand. The one changed line in
  `leaderboard_entry.csv` is 59019104 going from pending to its score.
- **No secrets, no organisation claims.** CSV rows of public leaderboard and notebook metadata only.
- **No compute, no submission.** Read-only Kaggle calls.
- **Tests:** `python3 -m pytest -q`: 554 passed, 9 skipped.

## Findings

- **Blocking:** none.
- **Should fix:** none.
- **Nits:** the scout again proposed a lead whose claim is a quoted score (#194 fixed quoted config names, not
  phrases such as "0.22 Public" beside a statement that the score is someone else's). With two readings left before
  the check ends on 2026-12-02, each lead is read by hand, as this PR does, and the parser is left as it is.

## Verdict

approve
