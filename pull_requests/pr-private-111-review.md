# Private PR 111 review: ledger verdicts for locator, batch, compaction, answer cap

Closes #110 (private). Range: `origin/main..docs/110-ideas-locator-batch-close`. Files:
`analysis/ideas.csv`, `analysis/steering.csv`, `analysis/ideas.xlsx`, `README.md` (Ideas
section), `tests/test_research_ledger.py`.

## Scans

- **Secrets:** none. CSV and README only.
- **Real data:** practice-task counts and run labels already in findings 14 / 16 / 18 and E10; analyzer
  inventory reuses the cached `/tmp/cba-spans` download (no new warehouse pull this commit).
- **Cost:** CPU only. No GPU, Colab, or Kaggle submission.

## Findings (verified)

- ✅ `behavior-locator` → up: top-5 69→88 of 129; 18 of 50 misses into top 5; 3 regressions; ~1.9 s;
  still needs package `31B-c32t6-locator`.
- ✅ `batched-reads` → up (strongest time): 104/105 call_cap free ≥3 calls; model-turn save, not 1.4 s
  tool time; steering text is find.py shows top-function code.
- ✅ `compaction-threshold` → no_clear_move / Closed: harness-fixed 14,336 / keep 5.
- ✅ `answer-length-cap` → down / Closed: ~100-token typical; ~12 tokens/turn.
- ✅ `from-traces-write-refused-outside-workspace` → up / helped, adopted (E10: 113→24 refused writes;
  practice 31→36).
- ✅ `cap-long-answers` closed as duplicate of `answer-length-cap`; `from-traces-context-wipes` closed
  (4/294); `from-traces-no-patch-gave-up` merged into `early-first-patch`.
- ✅ `larger-output-ceiling` / `new-file-verification` result_text fixed (Repair Lab 0.12 vs 0.22; not
  our run).
- ✅ `restart-after-first-edit` / `by-name-edit` → no_clear_move (CPU estimates only).
- ✅ `single-agent`: package still ships `sub_agents/code_analyzer.yaml`; 0 calls / 0.0 s a task on
  294 recorded 31B runs.
- ✅ Parked at priority 1: owed-baseline-72, one-gpu-versus-four, pipeline-doctor-on-off,
  none-or-empty-guards, status-policy, budget-aware-additions.
- ✅ Waiting: steered `batched-reads`, then engine `failure-derived-prompt` (94).

## Compliance

| Rule | Result |
|---|---|
| No number is a result until a run produced it | ✅ cites findings 14/16/18, E10, span inventory |
| Issue / branch / Closes | ✅ #110, `docs/110-ideas-locator-batch-close`, `Closes #110` |
| Below top 10%: new mechanisms first | ✅ early-first / budget-aware / short-anchors / e4b-all leave the ranked queue |

## Checks

- `python -m pytest -q tests`: 225 passed, 5 skipped.
- `python analysis/research_ledger.py --next`: `batched-reads`.
