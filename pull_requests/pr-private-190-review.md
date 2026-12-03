---
pr: 190
branch: fix/189-entry-ledger-from-kaggle
title: "000 BUG2: refresh the entry ledger from Kaggle's submissions list"
author: jcbowyer
reviewed_at: 2026-11-27
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; the refreshed file was compared with the live submissions list)
verdict: approve
---

# PR Review: refresh the entry ledger from Kaggle's submissions list

## Summary

Closes #189. The daily brief had been reading a ledger frozen on 2026-11-20. `--from-kaggle` keeps it current from
Kaggle's own list, and the refreshed file matches that list row for row. Approve.

## Checks

- **Regression tests first:** the 4 new tests failed on the missing flag and functions before the code existed. They
  cover:
  - the timestamp format;
  - new entries;
  - no invented finish time;
  - known terminal texts kept;
  - the 50-call entry no longer pending;
  - the missing token.
- **Never guessed:**
  - The submissions list carries no completion time, so terminal rows without one read `unknown`. That matches the
    module's rule ("Unknown times are the literal `unknown`, never guessed").
  - COMPLETE with no score is written as `complete, no score`, not as a timeout. The only exception is where a record
    already says timeout: the watcher for 58575084, and #86 for 58622854.
- **Settings first:** the token check runs before `build()` or any write (tested: no output file).
- **Idempotent:** the refresh overwrites the file from `build()`, plus rows already on disk, plus Kaggle. A second run
  gives the same file.
- **Matches the source:** 13 rows against 13 submissions. Scores 0.12 / 0.15 / 0.12 / 0.06 for 58685342, 58752620,
  58818327 and 58890353, and 58959264 pending, as `kaggle competitions submissions` shows.
- **Full suite:** 528 passed, 8 skipped.

## Nits (not blocking)

- The forced-pending block for 58622854 in `build()` is now dead: that entry is terminal from `UNKNOWN_WALL`. It's
  harmless, and can go when the file is next touched.
- New entries carry no budget columns (`budget_calls`, `budget_minutes`), because `ENTRY_META` stops at 58622854.
  Filling them needs each package's eval_config, which is out of scope.

## Verdict

approve
