---
pr: 68
branch: data/67-wrong-patches-and-daily-brief
title: "000 CHORE: sort hard36 wrong patches and daily steer brief"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session check (2026-11-23), landing only the patch sort as the owner approved
verdict: approve-with-nits
---

# PR Review: sort hard36 wrong patches (patch sort only)

## Summary

Closes #67. The owner approved landing this PR (session of 2026-11-23) as the wrong-patch sort only. `main` was merged
in; history was not rewritten. What lands, against `main`:

- `analysis/patch_sort_hard36.py`: sorts each failed patch on the Kaggle hard36 runs into one of four kinds: wrong
  file, right change plus a stray file, broke another test, right file but wrong change. Ids and counts only, never
  task text.
- `analysis/patch_sort_hard36.csv` (20 failed patches across `k-c31be8-hard36` and `k-c31be8-calls50-hard36`, 10
  each: 14 right_file_wrong_change, 6 wrong_file) and `analysis/patch_sort_patterns.csv`.
- `tests/test_patch_sort_hard36.py` with its fixture.

## What was left out, and why

- **Shared files:** `README.md`, `analysis/ideas.csv`, `ideas.xlsx`, `steering.csv`, `steer_snapshot.md`,
  `sync_learnings.py`, `daily_brief.py`, `tests/test_research_ledger.py` and `tests/test_sync_learnings.py` are
  `main`'s. `main` has moved on since (#70 carries the daily brief; #104 to #143 rewrote the ledger and steering), and
  this PR's steering (`covering-tests-pr56` and the wrong-patch row on top) is stale.
- **`analysis/gpu_queue_after_refresh.md`:** a queue for the Nov 22 refresh, now past.
- **`analysis/systemd/gemma-daily-brief.{service,timer}`:** a timer that sends a daily ntfy message. It is outside the
  patch sort, and a scheduled push to an outside service is the owner's to add on its own.
- **`analysis/failure_pattern.csv`:** the PR appended its four kinds there, but their `run_count` counts run labels,
  where the other rows count runs. The same four rows are kept in `analysis/patch_sort_patterns.csv`.
- **`pull_requests/pr-67-review.md`:** an existing review record on `main`, kept as it is.

## Checks

- `pytest -q tests` on the merged branch: 336 passed, 3 skipped (the 2 new patch-sort tests included).
- The table's counts match the PR's description (14 and 6).

## Findings

- Blocking: none.
- Nit: the sort can't be regenerated here; it needs the downloaded hard36 runs and verdicts (the usage line in the
  script says which). It is a count from recorded patches, labelled as such.
- Nit: the PR's title still mentions the daily brief, which this landing leaves out.

## Verdict

**approve-with-nits**
