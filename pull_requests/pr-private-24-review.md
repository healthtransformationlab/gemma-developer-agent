# Private PR 24 review: the code scorers read the Unity Catalog trace shape and score each load as it lands

Closes #23 (private). Range: `origin/main..chore/23-scorers-uc-shape`. Files: `analysis/mlflow_scorers.py`,
`analysis/score_new_traces.py` (new), `tests/test_mlflow_scorers.py`.

## Scans

- **Secrets:** none. The script reads the workspace from `DATABRICKS_HOST` and fails naming it when it is missing.
- **Real data:** none. Tests use hand-built spans.
- **Cost:** the code scorers call no model. `--judge` calls the Free Edition endpoint once per failed run, only when
  asked for.

## Findings (verified)

- 🟡 Should fix (not blocking): a turn with two tool calls now gives two steps with the same `num`. The old shape gave
  one step (the first call). Measures that count steps or read the last check before submitting see the second call
  now. That is more faithful, but scores on reloaded traces can differ a little from the 414 scored before. US3's
  count check compares them.
- 🔵 Nit: `already_scored` looks only at the `solved` scorer's value. Every run of `SCORERS` writes it, so it stands for
  the set.
- ✅ The judge's evidence picker (`grounding_evidence`) reads `tool`, `args.filepath` and `output`, which the new shape
  gives in the same form. No change was needed.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ `test_steps_from_a_unity_catalog_shape_trace` failed before the change |
| Idempotent | ✅ a trace scored at this version is skipped |
| Settings checked first | ✅ `DATABRICKS_HOST` and the experiment, before any search |

## Checks

- `pytest -q tests`: 127 passed, 3 skipped (with MLflow).
- Without MLflow, the scorer and judge tests: 22 passed, 1 skipped. The rest of that suite has 2 `yaml` import errors
  on `main` as well; that venv lacks yaml, and CI doesn't.

## Verdict

Ready to merge once CI is green.
