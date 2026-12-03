# Private PR 26 review: score new traces from search_traces' columns, in the experiment they live in

Closes #25 (private). Range: `origin/main..fix/25-score-new-traces-df`. Files: `analysis/score_new_traces.py`,
`tests/test_mlflow_scorers.py`.

## Scans

- **Secrets:** none. **Real data:** none; tests use a hand-built DataFrame. **Cost:** none; code scorers only.

## Findings (verified)

- 🔴 Fixed here: PR 24's script could not score anything. Its tests checked `already_scored` on objects, but never ran
  the selection against the DataFrame `search_traces` really returns. The regression test now builds that
  DataFrame, with the `trace` column as JSON text.
- 🔴 Fixed here: `evaluate()` needs an active experiment. Setting it with the experiment's trace location matches
  the loader, so assessments go where the traces are.
- 🟡 Should fix (not blocking): `main` itself (the MLflow calls) has no test; it was checked by a real run, recorded in
  the PR.

## Compliance

| Rule | Result |
|---|---|
| A bug gets a regression test before the fix | ✅ both new tests failed first |
| Idempotent | ✅ a second run scored 0 |

## Checks

- Real run on `devset-m31be-c1`: 33 scored, then 0.
- `pytest -q tests`: 129 passed, 3 skipped. Without MLflow or pandas: 23 passed, 2 skipped (scorer and judge tests).

## Verdict

Ready to merge once CI is green.
