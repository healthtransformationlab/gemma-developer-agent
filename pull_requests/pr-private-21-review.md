# Private PR 21 review: a requirement-grounding judge for failed runs

Closes #20 (private). Range: `origin/main..chore/20-grounding-judge`. Files: `analysis/mlflow_judge.py` (new),
`tests/test_mlflow_judge.py` (new).

## Scans

- **Secrets:** none. The judge reads traces already on the experiment, which were scrubbed when they were loaded
  (`telemetry.scrub_value`). It calls the endpoint with the workspace's own login; no credential is in the code.
- **Real data:** none. Tests use hand-built steps. Task texts are the public practice set's, and they stay in the
  workspace, not in this repository.
- **Cost:** none billed. The judge runs on `databricks-gpt-oss-120b`, a serving endpoint the Free Edition workspace
  provides. 65 calls took 178 seconds.

## Spot-check: the judge's verdicts against a second rater

The second rater was another model, not a person, working only from the items. It did not see the judge's answers.
Unlike the judge, it also saw the reference fix, which is the point of the check: it can tell whether "supported" was
the change actually needed.

It rated 40 items: all 17 verdicts that were not `supported`, plus 23 of the 48 `supported` ones, drawn with seed
20261117. Rows are the judge's verdicts, columns the second rater's.

| Judge \ second rater | supported | partial | contradicted | insufficient | total |
|---|---|---|---|---|---|
| supported | 8 | 4 | 2 | 9 | 23 |
| partial | 0 | 3 | 2 | 1 | 6 |
| contradicted | 0 | 4 | 1 | 4 | 9 |
| insufficient | 0 | 0 | 0 | 2 | 2 |

- Exact agreement: 14 of 40 (kappa 0.18). Agreement on three groups (supported / partial or contradicted / could not
  tell): 20 of 40 (kappa 0.30).
- **When the judge said something was off, the second rater agreed 17 of 17 times** (95% CI 0.82 to 1.00).
- **When the judge said `supported`, the second rater agreed 8 of 23 times** (0.19 to 0.55). For 9 of the other 15,
  the second rater said the reference fix depends on something the task text never states.
- Weighting the 23 sampled `supported` items up to all 48, the second rater would call about 17 of the 65 failures
  `supported`, 26 `insufficient`, 15 `partial` and 7 `contradicted`. The judge said 48 were `supported`.
- The second rater found that 29 of the 40 reference fixes depend on a detail the task text does not give: a name, a
  signature, a message or a format. Weighted to all 65, that is about 50.

## Findings (verified)

- 🟡 Should-fix, deferred: **use `supported` only as "not obviously off", never as "right idea".** The judge cannot
  see the reference fix, so it cannot know when the text leaves out the detail the tests check. Its other verdicts
  held up 17 of 17 and can be used as they are. The docstring says so in a follow-up, not here.
- 🟡 Should-fix, deferred: the rationales paraphrase more often than they quote, though the instructions ask for a
  quote. A follow-up could reject a rationale with no quoted line and ask again.
- 🔵 A rule found what the second rater flagged on its own. **7 of the 65 failed patches change no library file**:
  every file they touch is a scratch script such as `repro.py` or `debug_padding.py`. On the passable tasks that is 4 of
  the public bundle's 36 failed patches and 3 of our 29 (`rca/scratch_only.py`, 258 runs). None of these 7 was
  solved, and the judge called all 7 `contradicted`. It is a backlog item, not a leaderboard one: 7 of 65 at most, and
  more turns would not supply the detail the text leaves out.
- ✅ The evidence the judge is shown is a pure function, tested without MLflow. Each verdict carries `judge_version`,
  `judge_model` and `evidence_chars` in its metadata.

## What this says about why runs fail

The judge on its own suggested that most failed patches had the right idea and the wrong details. The spot-check
does not bear that out. About a quarter of the 65 had the right idea. About four in ten failed on a detail the task
text does not give. About a third were partial or wrong. This matches the earlier finding that clarity of the task
text decides most outcomes.

The host says the hidden tasks were edited so that the text gives what the tests check. If so, the four in ten that
fail for a missing detail mostly won't occur on the leaderboard. The partial and wrong third is the part a change to
the agent can reach.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ the tests failed (no module) before `analysis/mlflow_judge.py` existed |
| No number is a result until a run produced it | ✅ the counts name MLflow runs (pilot `b0f0a411908b4ea9ae3c20a8d9ffdada`, full `2976b6f33a9046ba97bc1ec267bc9bbb`) and label the second rater as a model |
| Label simulated output | ✅ nothing simulated |

## Checks

- `python -m pytest -q tests`: 124 passed, 3 skipped, in a venv with MLflow.
- Without MLflow, `tests/test_mlflow_judge.py` and `tests/test_mlflow_scorers.py`: 19 passed, 1 skipped.
- CI on the PR's first commit: `check` and `conventions / check` both green.

## Verdict

Ready to merge once CI is green on this commit. The deferred items are #22.
