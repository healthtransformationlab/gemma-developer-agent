---
pr: 155
branch: docs/154-e4b-nothink-result
title: "000 CHORE: record the E4B thinking-off check (E19); E4B-all stays as booked"
author: jcbowyer
reviewed_at: 2026-11-24
reviewer: in-session checklist (each number recomputed from the two run tables; tests run)
verdict: approve
---

# PR Review: record the E4B thinking-off check (E19)

## Summary

Closes #154. It records the Colab run of E4B-all with thinking off (`devset-e4b-nothink`, commit 0c10416) against
E4B-all with thinking at 4,096 (`devset-e4b-all-k`) on the same 23 development tasks. It applies the rule set before
the run and keeps the 2026-11-25 entry as booked. It also brings the leaderboard rows up to date: 58685342 0.12,
58752620 0.15, and 58818327 pending.

## Numbers checked

- Solved: 4 of 23 against 5. Paired: gained fastapi_14492; lost fastapi_14463 and fastapi_14873; both runs solved
  fastapi_14301, rich_3454 and rich_3905. Exact McNemar on the 3 tasks that differ: p = 1.00.
- Empty patches: 1 (fastapi_14873) against 2.
- Mean tool calls: 16.1 against 11.7. Mean model calls: 20.2 against 14.0. Mean output tokens: 6,883 against 5,735.
- 5-minute cap hits, from `error_text`: 3 (fastapi_14463, fastapi_14873, rich_3454) against 2 (fastapi_14986,
  rich_3454). Call-cap hits: 1 (fastapi_15280, 40 calls) against 0.
- Rule from #154: 5 or more solved and 2 or fewer empty patches. 4 < 5, so keep E4B-all as booked. The decision
  follows the rule as written.
- The run's settings record `agent_commit_sha` 0c10416d… and `thinking_budget` 0, on an A100 40GB. The baseline ran on
  Kaggle 4xL4, and the row says the times aren't comparable.

## Findings

- Blocking: none.
- Nit: 23 tasks can't separate 4 from 5 (p = 1.00). The row says the result is no difference shown, and that the
  mechanism moved (more calls, fewer empty patches) without turning into solves. That reading is fair to the data.
- The settings file was scanned for credentials: none. It holds model, server and budget settings only.
- The agent branch `chore/154-e4b-nothink-colab` is correctly left unmerged. It is the run's record, and merging it
  would change the root package.

## Checks

- `pytest -q tests`: 375 passed, 3 skipped.
- Nothing here submits or starts a run.

## Verdict

**approve**
