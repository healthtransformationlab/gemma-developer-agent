# Private PR 18 review: the per-run measures as MLflow code scorers

Closes #17 (private). Range: `origin/main..chore/17-mlflow-scorers`. Files: `analysis/mlflow_scorers.py` (new),
`tests/test_mlflow_scorers.py` (new).

## Scans

- **Secrets:** none. The scorers read traces already on the experiment; no credentials in code. Trace content was
  scrubbed when it was loaded (`telemetry.scrub_value`).
- **Real data:** none. Tests use hand-built steps.
- **Cost:** none. Code scorers only; no model is called. The proposed AI judge is not part of this PR.

## Findings (verified)

- 🟡 Should-fix, deferred: "existing test" is decided from paths. A pytest run with no path counts as an existing test,
  and a test file the agent created with a shell command (not `write_file`) would be miscounted as existing. Rare in
  the traces read; worth a note when the counts are used.
- 🟡 Should-fix, deferred: "passed" reads the tool's status, exit code and the words "failed", "error" and
  "Traceback" in the output. An own script that prints nothing and exits 0 counts as passed, which is what the agent
  saw too, so it matches the question asked.
- 🔵 Nit: `read_existing_test` looks at `read_file` only, not `cat` or `sed` of a test file through `run_command`;
  the older scratch measure did the same, so the two agree.
- ✅ Agreement with the older tables on 258 big-model runs: `solved`, `ran_tests` and `compaction_count` agree on all.
- ✅ The evaluation run and the pilot are tagged with `scorer_version` and `is_pilot`, and every value carries the
  version in its metadata, so a later change to a scorer can be told apart.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ the tests failed (no module) before `analysis/mlflow_scorers.py` existed |
| No number is a result until a run produced it | ✅ the counts in the PR name the MLflow runs and are labelled counts after the runs |
| Issue changes recorded | ✅ the rename to `ended_code` is a dated line on #17 |

## Checks

- `python -m pytest -q tests`: 122 passed in a venv with MLflow.
- CI's first run failed one test: `test_every_scorer_is_listed_with_a_version` needs MLflow, which CI does not install
  (`SCORERS` is empty there). Reproduced in a venv without MLflow (1 failed, 14 passed), then fixed with a skip when
  MLflow is missing, as the scenario tests skip without their libraries: 14 passed and 1 skipped without MLflow,
  15 passed with it.
- `mlflow.genai.evaluate` over 414 traces: all scored (run `48e680a490b74dc882ca6f358793ff90`).

## Verdict

Ready to merge once CI is green.
