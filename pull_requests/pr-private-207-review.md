---
pr: 207
branch: chore/187-001-scout-20261201
title: "001 CHORE1: scout reading of 2026-12-01"
author: jcbowyer
reviewed_at: 2026-12-01
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran .claude/review-rubric.md itself; the two proposed leads read as text, never run)
verdict: approve
---

# PR Review: scout reading of 2026-12-01

## Summary

Refs #187. It records the daily scout reading: two leaderboard-line rows, seven notebook rows, two proposed leads with
their steering rows, and the pending last entry from Kaggle's list. Every number was written by the scout or the entry
tool. Approve.

## Scope of Change

- Files changed: 5, all under `analysis/`.
- Commit: `001 CHORE1: scout reading of 2026-12-01`.
- Range reviewed: `main..chore/187-001-scout-20261201`.

## Checks

- **Numbers come from a run.** The line rows are the scan's own output (main board at 2026-12-01T15:24Z: top 0.24,
  line 0.20, us 0.17 at rank 3,314 of 7,169; small board from the host's output of 2026-11-29: top 0.12, line 0.08,
  us 0.06 at rank 684 of 1,684). The entry row (59188520, pending since 2026-12-01T04:05:31Z) matches Kaggle's
  submissions list read the same hour.
- **The leads were checked before being believed.** Both were pulled into their own untrusted folders and read as
  text. Neither claim is the notebook's own score:
  - `adilshamim8/the-gemma-4-developer-agent-101` says its bundle has not been scored and claims no leaderboard
    score;
  - `evgendvorkin/gemma-4-3-agents-33-experiments` gives its own latest public score as 0.10 (0.17 and 0.20 on
    earlier versions) and says its shipped package has no score yet.
  The PR says so, and both leads keep `rounds_left_count` 0.
- **Rows are written, not edited.** The scout and the entry tool appended them; no row was changed by hand.
- **No secrets, no organisation claims.** CSV rows of public leaderboard and notebook metadata only.
- **No compute, no submission.** Read-only Kaggle calls.
- **Tests:** `python3 -m pytest -q`: 554 passed, 9 skipped.

## Findings

- **Blocking:** none.
- **Should fix:** none.
- **Nits:** the scout again proposed leads whose claim is a quoted score. With one reading left before the check ends
  on 2026-12-02, each lead is read by hand, as this PR does, and the parser is left as it is.

## Verdict

approve
