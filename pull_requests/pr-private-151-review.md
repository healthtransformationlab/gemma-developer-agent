---
pr: 151
branch: chore/150-c36t6-locator-package
title: "000 CHORE: package 31B-c36t6-locator and book it in the leaderboard plan"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (package compared file by file with 58752620's zip; tests run)
verdict: approve
---

# PR Review: package 31B-c36t6-locator and book it in the leaderboard plan

## Summary

Closes #150. On 2026-11-23 the owner switched the 2026-11-24 entry from 31B-lean to 31B-c36t6-locator. This PR adds
that package with a reproducible build, records the switch in `docs/leaderboard-plan.md`, and brings the plan's table
up to date.

## Checks

- **Package:** 12 of the 13 files have the same sha256 as 58752620's zip (`15902bbc`), each pinned in
  `tests/test_31b_c36t6_locator_build.py`. Only `eval_config.yaml` differs: `max_tool_calls` 36 in place of 32, plus a
  comment giving the reason. Two builds give the same zip, sha256 `493028dad2adc60a`, which is the zip the scheduled
  submission checks.
- **Plan:**
  - 31B-e8-fix-c32t6 now shows 0.12, as the Kaggle submissions list says for 58685342.
  - New rows: 31B-c32t6-locator (58752620, pending), 31B-lean (replaced before submitting) and 31B-c36t6-locator
    (booked for 2026-11-24, with the E4B fallback).
  - E4B-all is booked for 2026-11-25.
- **Tests:** the three that pinned the old plan state (E4B-all held, 31B-e8-fix-c32t6 pending) now pin the new one,
  and a new test checks the 2026-11-24 booking. `pytest -q tests`: 356 passed, 3 skipped.

## Findings

- Blocking: none.
- **The run-time projection is an estimate.** Recorded Kaggle hard36 traces are cut at each budget and scaled by 1.4×,
  which the two scored 31B-e8 runs suggest: one finished and one timed out at a projected 11.6 h. The row says how it
  was computed.
- Nothing here submits anything. The scheduled check submits the booked entries, on the owner's approval of
  2026-11-23.

## Verdict

**approve**
