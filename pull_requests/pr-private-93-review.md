# Private PR 93 review: CPU estimate of two context changes

Closes #92 (private). Range: `origin/main..docs/92-context-time-two-changes`. Files:
`analysis/context_time_two_changes.py` (new), `analysis/context_time_two_changes.csv` (new),
`tests/test_context_time_two_changes.py` (new), `docs/findings.md` (finding 14),
`docs/superpowers/plans/2026-11-21-context-time-two-changes.md` (plan).

## Scans

- **Secrets:** none in the diff. The script reads `DATABRICKS_HOST` / `DATABRICKS_TOKEN` from the environment at
  run time; they are not written to the CSV or findings.
- **Real data:** competition task text can appear in temporary SQL downloads; temps are deleted after a successful
  run. The committed CSV holds ids, codes, counts and shares only.
- **Cost:** CPU / SQL warehouse only. No GPU, Colab, or Kaggle submission.

## Findings (verified)

- ✅ Token counts live on model-turn attributes; tool args/outputs on tool spans; model-turn prompts are not stored
  (`mlflow.spanInputs` absent). Reported as missing, not guessed.
- ✅ Context overflow on these runs is the four `ContextWindowExceededError` / “maximum context length” endings;
  recorded turn peaks on those tasks are 13–15k, so “overflows avoided” is correctly left unclaimed.
- 🟡 Shares use chars/4 and can sum above 1 against the meter; the finding states that.
- 🟡 Restart savings assume the post-edit conversation needs only the issue + 150-word handover + new material; it
  does not model re-reading files the agent would fetch again after a restart.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ 11 tests failed (no module) before `analysis/context_time_two_changes.py` existed |
| No number is a result until a run produced it | ✅ finding 14 names the UC runs and labels the section as a CPU estimate |
| Issue / branch / Closes | ✅ #92, `docs/92-context-time-two-changes`, `Closes #92` |

## Checks

- `python -m pytest -q tests/test_context_time_two_changes.py`: 11 passed.
- Script download total ~39 MB (under 200 MB); `/tmp/context_time_two_changes` deleted after the run.
