# Private PR 11 review: open-navigator bug scenarios in a FastAPI app, as an aid

Closes #10 (private). Range: `origin/main..chore/10-onav-scenarios`. New: `aids/onav-scenarios/` (app, scenarios, builder, README), `tests/test_onav_scenarios.py`.

## Scans

- **Secrets:** none. **Real data:** none; the app, its records and URLs are synthetic (`*.example` hosts). **Organization claims:** none.

## Findings (verified)

- 🟡 Should fix (not blocking): the tasks are checked with plain local pytest, not yet with the competition's verifier, and are not yet packed for an agent run. The README says so.
- 🔵 Nit: the scenarios are written by us, so fixes are tiny (+1 to +4 lines) and statements regular; the README says they may be easier than real tasks. That fits an aid, not a measure.
- 🔵 Nit: nothing under `aids/` is a submission entry (`agent.yaml`, `prompts/`, `skills/`, `configs/`, `eval_config.yaml`), so a packed submission does not carry it; a test checks `skills/onav-scenarios` does not exist.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ `build_tasks.py --check` is the scenarios' test; the repo test runs it (skipped where the libraries are missing) |
| No number is a result | ✅ the README's 10 of 10 is the check's output, dated |
| Label simulated | ✅ labelled an aid, written by us |
| Others | n/a |

## Checks

- `python -m pytest -q tests`: 102 passed, 2 skipped (the scenario check skips without fastapi); with the libraries installed, `tests/test_onav_scenarios.py`: 2 passed.
- `build_tasks.py --check`: 10 of 10 fail with the bug and pass with the fix; a rebuild gives identical tasks.

## Verdict

Ready to merge. It starts no run and changes no submission file.
