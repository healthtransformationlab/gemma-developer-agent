# Plan: CPU estimate of two context changes (#92)

## Goal

From Unity Catalog traces of `devset-c31be8fix-c*`, `devset-c31be8-c*`, and `k-c31be8-hard36`, estimate peak-token and wall-time savings for (1) function-scoped reads and (2) restart-after-first-edit. Label every number as a CPU estimate from recorded runs.

## Files

- `analysis/context_time_two_changes.py` — fetch (SQL), reconstruct, simulate, fit, write CSV
- `tests/test_context_time_two_changes.py` — unit tests on synthetic events (TDD)
- `analysis/context_time_two_changes.csv` — per-task results
- `docs/findings.md` — short labelled section
- `pull_requests/pr-private-<n>-review.md` after PR opens

## Approach

1. SQL-export compact event rows (tokens, times, tool I/O) under 200 MB; delete temps.
2. Baseline: peak input tokens, overflow flag (string search), OLS of turn seconds on input tokens (pooled), `run_family` column.
3. Reconstruct prompt growth from recorded tool outputs + prior model messages (`chars/4`); compare to recorded `input_tokens`.
4. (1) Replace each `read_file` output with enclosing-function text via `ast`, else line-count from inputs.
5. (2) At first `edit_file`, keep issue + 150-word handover from the prior model message; drop earlier history for later turns.
6. Report solved vs unsolved: peak before/after, overflows avoided, seconds saved from the fit.

## Test order

Failing tests for `est_tokens`, AST enclosure, history reconstruction / thought re-send check, both simulations, linear fit, then implement.
