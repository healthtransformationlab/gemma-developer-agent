# Private PR 109 review: CPU estimate of compaction, batched reads and answer length

Closes #108 (private). Range: `origin/main..docs/108-compaction-batch-answer`. Files:
`analysis/compaction_batch_answer.py` (new), `analysis/compaction_batch_answer.csv` (new),
`tests/test_compaction_batch_answer.py` (new), `docs/findings.md` (finding 18), `analysis/ideas.csv`
(batched-reads / compaction-threshold / answer-length-cap rows).

## Scans

- **Secrets:** none in the diff. The script reads `DATABRICKS_HOST` / `DATABRICKS_TOKEN` (or the DEFAULT
  profile) at run time; they are not written to the CSV or findings.
- **Real data:** competition task text can appear in temporary SQL downloads under `/tmp/cba-spans`; the
  committed CSV holds ids, codes, counts and percentiles only.
- **Cost:** CPU / SQL warehouse only. No GPU, Colab, or Kaggle submission.

## Findings (verified)

- ✅ No compaction/summarization span in these OTEL rows; drop > 1 500 input tokens is the scorer rule, stated
  as such.
- ✅ Compaction: 254/294 tasks; ~turn 21; ~26 s at drop vs ~10 s before / ~5.5 s after; `cached_token_count` 0.
- ✅ Batched reads ignore model turns between tools; 104/105 call_cap runs free ≥3 calls; wall-clock tool save
  ~1.4 s mean.
- ✅ Answer length: p99 cap saves ~11–12 tokens/turn mean; tails mostly visible text.
- ✅ Rulebook / dataset-format: `eval_config` budgets only; `events_compaction` is harness/`_settings.json`
  (14 336 threshold, keep 5), not a documented submission knob.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ tests existed before the full warehouse CSV; 8 passed |
| No number is a result until a run produced it | ✅ finding 18 names the UC runs and labels the section as a CPU estimate |
| Issue / branch / Closes | ✅ #108, `docs/108-compaction-batch-answer`, `Closes #108` |

## Checks

- `python -m pytest -q tests/test_compaction_batch_answer.py`: 8 passed.
- Script download total ~39 MB (under 200 MB).
