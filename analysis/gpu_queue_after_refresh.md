# GPU queue after the Kaggle hours refresh

Refresh: Saturday 12:00 AM UTC (Friday 6:00 PM Central). Until then, do not start a GPU run. The remaining hours from before the refresh stay unused.

## #1 — covering tests (PR 56), waiting on owner yes

| Field | Value |
|---|---|
| Idea | `covering-tests-pr56` |
| Change | `feat/55-edit-run-covering-tests` (PR 56): after a successful `edit.py` write, run the covering tests |
| Machine | Kaggle 4×L4 |
| Tasks | hard36 (36 harder tasks) |
| Baseline | `k-c31be8-hard36` (11 of 36, mean 253 s) |
| Proposed label | `k-covertests-hard36` |
| Status | **Ready to launch after refresh. Not started. Waiting on an explicit yes in the session that starts it.** |

**Gate:** `k-covertests-hard36` must report mean seconds per task against the baseline's **253**. It is **not a candidate** if it is slower than 253 s mean (even if resolve count rises). Speed is part of the verdict because 36 calls at 8 minutes already timed out once on the leaderboard.

Do not use the leftover hours before the refresh for this run.

When quota allows a start, write `analysis/gpu_ready.json` with `label`, `hours_cost`,
`hours_left`, and `one_change`. The control panel sends `needs_you` (Yes starts the run).
After grading, write `analysis/gpu_graded.json` with `label`, `one_change`, `solved`,
`baseline_solved`, `mean_seconds`, `gained`, and `lost` for a `result` message.
When the run beats the baseline, the ntfy title is "A better agent was found" and
the first body line names `one_change`.
