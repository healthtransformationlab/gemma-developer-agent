---
pr: 139
branch: docs/138-lean-output-tokens
title: "000 DOCS36: record that 31B-lean did not cut output tokens a turn (E18)"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (each number recomputed by the authoring agent from the three saved tables)
verdict: approve
---

# PR Review: record that 31B-lean did not cut output tokens a turn

## Summary

Closes #138. It adds the mechanism result to E18 and to the `lean-context-bundle` idea row. 31B-lean averaged 212
output tokens a turn on `k-lean-hard36`, against 217 for 31B-e8 on the same machine and tasks. The 5% shorter mean
task comes from the 7-minute cap.

## Numbers checked

- 204,006 output tokens over 961 model calls in
  `analysis/runs/gemma-4-31b-it-qat-w4a16-ct_swegemma_k-lean-hard36.csv`: 212 a turn, 5,667 a task (36 tasks).
- 217 a turn over 870 turns for `kaggle_4xl4` (36 tasks) in `analysis/turn_output_tokens.csv`.
- 1,011 model turns summed from `n_model_turns` for the 36 `k-c31be8-hard36` rows of
  `analysis/compaction_batch_answer.csv`; 217 x 870 / 1,011 = 187.
- Range: 212 against 217 is -2.3%; 212 against 187 is +13.4%.

## Findings

- Blocking: none.
- The comparison mixes sources (runner counters against trace spans). The entry says so and gives a range, not one
  number.
- No result is claimed beyond the saved tables. The planned 2026-11-24 entry is unchanged.

## Checks

- `pytest tests/test_research_ledger.py tests/test_ideas_view.py`: 29 passed.
- `analysis/ideas.csv`: only that row's result cell changed (diff of one line).

## Verdict

**approve**
