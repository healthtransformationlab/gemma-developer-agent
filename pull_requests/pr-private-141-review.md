---
pr: 141
branch: docs/140-e18-tokens-one-source
title: "000 DOCS37: give E18's output tokens a turn from one source"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (each number recomputed by the authoring agent from one Unity Catalog query)
verdict: approve
---

# PR Review: give E18's output tokens a turn from one source

## Summary

Closes #140. It replaces #138's "-2% to +13%" with one figure from the Unity Catalog span table, counting both runs
the same way: 31B-lean 212 output tokens a turn against 31B-e8's 218, so 2.6% fewer a turn and 4.3% fewer a task.
The conclusion is unchanged: no drop on the scale lean was built for.

## Numbers checked

- `k-c31be8-hard36`: 36 traces, 1,011 model turns, 978 with token counts, 213,194 output tokens: 218.0 a turn and
  5,922 a task.
- `k-lean-hard36`: 36 traces, 995 model turns, 961 with token counts, 204,006 output tokens: 212.3 a turn and 5,667
  a task. That matches the run table (204,006 over 961 calls).
- 212.3 / 218.0 = -2.6%; 5,667 / 5,922 = -4.3%.
- `k-lean-hard36` was loaded with `kaggle/load_agent_traces.py` (written 36, skipped 0, failed 0).

## Findings

- Blocking: none.
- #138's "+13%" end was an error: it assumed 31B-e8's 1,011 turns all lay behind the 217 figure. This PR corrects the
  record; it doesn't rewrite #138's text.

## Checks

- `pytest tests`: 324 passed, 3 skipped.
- Running `tests/test_research_ledger.py` before `tests/test_ideas_view.py` alone fails one test on an import path,
  on main as well; it's an existing ordering dependency, not this change.

## Verdict

**approve**
