---
pr: 161
branch: data/160-e4b-pub-safety-run
title: "000 CHORE: record E4B-pub's safety run (E20); it stays slot A's fallback"
author: jcbowyer
reviewed_at: 2026-11-25
reviewer: in-session checklist (each figure recomputed from the kernel's per-task results and E4B-all's run table; tests run)
verdict: approve
---

# PR Review: record E4B-pub's safety run (E20)

## Summary

Closes #160. It records the Kaggle 4xL4 run of E4B-pub that the owner approved, and applies the marks set before it.
E4B-pub stays slot A's fallback.

## Checks

- **Coverage.** 20 of the 23 tasks have a `result.json` in the kernel output, and the log ends mid-task with no error.
  The kernel's status is cancelled, from outside this session. The run table marks the 3 tasks it didn't reach as
  "not run".
- **Errors.** None of the 20 has an `agent_error` or `error_text`.
- **Time.** The 20 tasks average 83.8 s of agent time. E4B-all's `agent_seconds` on the same 20 average 107.2 s.
  Worst case for the 3 missing tasks at 480 s each: (83.8 × 20 + 3 × 480) / 23 = 135.5 s, under the 158 s mark.
- **Verdicts.** These come from `verification.is_resolved`. E4B-pub solved fastapi_14301, fastapi_14463, rich_3518 and
  rich_3905. E4B-all solved fastapi_14301, fastapi_14463, fastapi_14873 and rich_3905 of the same 20. The row says this
  isn't a ranking.
- **Quota.** `kaggle/gpu_quota.py` read 16.98 before and 18.49 after.
- `pytest -q tests`: 380 passed, 3 skipped.

## Findings

- Blocking: none.
- Nit: the "all 23 verdicts" mark wasn't met in full, because of the cancel. The row says so, and explains why its
  purpose (no harness or package error) is still answered by 20 clean runs.
- Nit: who cancelled the kernel is unknown. The owner is told.

## Verdict

**approve**
