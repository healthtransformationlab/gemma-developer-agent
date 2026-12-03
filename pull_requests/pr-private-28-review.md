# Private PR 28 review: the combined agent: the public Budget-Fit bundle plus our find.py --tests check

Refs #27 (private). Range: `origin/main..feat/27-cpub-tests-combined`. Files: `agents/cpub_tests/build.py`,
`agents/cpub_tests/section.md`, `tests/test_cpub_tests_build.py` (all new).

## Scans

- **Secrets:** none. **Real data:** none; the test's bundle is made up.
- **Third-party files:** the public bundle's four files are not committed (its notebook states no licence). They are
  read at build time from our private bundle dataset; only our section and the build recipe are here.
- **Cost:** the run uses the owner's Colab tabs, which the owner chose for this test on November 17; no Kaggle GPU
  hours.

## Findings (verified)

- 🟡 Should fix (not blocking): the section adds up to two tool calls (the install and `find.py --tests`) within the
  bundle's 28. The bundle already ends 34 of 97 tasks at the call cap, so a few more call-cap endings are possible.
  The paired result will show it.
- 🟡 Should fix (not blocking): the evidence for the change is that their agent rarely ran the repository's tests, and
  that runs whose last check was an existing test that passed were solved more often (19 of 29 against 38 of 72 for
  own scripts that passed). That is a correlation, not a test of the change; the Colab run is the test.
- 🔵 Nit: the skill comes from gemma-developer-agent `main`. The 31B-e bundle carried a later draft of `find.py`
  (the tests block, #3 here); `main`'s `--tests` mode was checked on a real repository.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ the test failed (no build script) before `build.py` existed |
| One change per entry | ✅ one behaviour: run the named tests before submitting (the skill is how it gets the names) |
| No number is a result until a run produced it | ✅ the counts cite runs; the combined agent's result is still to come |

## Checks

- `pytest -q tests`: 134 passed, 3 skipped. Without MLflow: the build test passes (5).
- The uploaded chunk 1 bundle, downloaded back: the section, the skill, 33 tasks, seed 20261110.

## Verdict

Ready to merge once CI is green. #27 stays open until the paired result is in.
