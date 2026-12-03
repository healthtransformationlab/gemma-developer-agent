# Private PR 30 review: read span attributes given as JSON text, so the step scorers work on Unity Catalog traces

Closes #29 (private). Files: `analysis/mlflow_scorers.py`, `tests/test_mlflow_scorers.py`.

## Findings (verified)

- 🔴 Fixed here: 7 of 12 code scorers returned `SCORER_ERROR` on all 655 Unity Catalog traces. The session reported
  them as scored on November 17 without checking the values. A SQL count of errors per scorer would have caught it;
  that count is now part of checking a rescore.
- 🔵 Nit: the five scorers that read tags or the patch were right all along, and keep their `.1` values beside the
  `.2` ones.

## Compliance

| Rule | Result |
|---|---|
| A bug gets a regression test before the fix | ✅ `test_uc_trace_attributes_given_as_json_text` failed first |
| Versioned, so old and new values can be told apart | ✅ `SCORER_VERSION` 2026-11-17.2 |

## Checks

- `pytest -q tests`: 130 passed, 3 skipped. Without MLflow: scorer and judge tests 24 passed, 2 skipped.
- Real rescore of `devset-m31be-c1`: 33 traces, 0 errors in any scorer at `.2`.

## Verdict

Ready to merge once CI is green.
