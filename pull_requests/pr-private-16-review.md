# Private PR 16 review: a second, harder set of open-navigator-style scenarios

Closes #15 (private). Range: `origin/main..chore/15-onav-hub-scenarios`. Files: `aids/onav-scenarios/civic_hub/`
(new), `aids/onav-scenarios/scenarios_hub.py` (new), `aids/onav-scenarios/build_tasks.py`, `aids/onav-scenarios/README.md`,
`tests/test_onav_scenarios.py`.

## Scans

- **Secrets:** none. The app's URLs are `example.invalid` and `city.example`; no tokens or keys.
- **Real data:** none. FIPS codes and county names are public identifiers, used as sample values; no people.
- **Open-navigator code or data:** none. `civic_hub` is written here; scenarios only name the kind of open-navigator
  change they imitate (owner's rule: scenarios stay in our own app, an aid only).

## Findings (verified)

- 🟡 Should-fix, deferred: the hub tests are skipped where httpx or rich is missing, as the first set's are, so CI may
  only run the structural test. The fail-to-pass check was run here in a venv with all five libraries (12 of 12), and
  the verifier was run here too. Left as is to match the first set.
- 🔵 Nit: several statements are long (43 to 52 words) because they name every public name and signature a test
  calls. That is deliberate (the hidden statements were edited to be sufficient), and seven others are 25 words or
  fewer, so the set covers both.
- 🔵 Nit: removing a feature leaves the bug version's file tidy except for one trailing blank line in two scenarios;
  harmless for the agent and the checker.
- ✅ The first set is untouched: built from this branch and from `main`, its 10 base commits and patches are identical.
- ✅ `max_added_lines` keeps the 15-line limit as the default; only the hub scenarios raise it, each explicitly.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ the three new tests failed before the set existed (2 failed), then passed |
| Aid kept apart from findings | ✅ README says so; no change to `docs/findings.md` |
| No number is a result until a run produced it | ✅ 12 of 12 and 0 of 12 come from the verifier run named in the README |
| Allowed file kinds, no symlinks | ✅ `.py` and `.md` only |

## Checks

- `python build_tasks.py --set hub --check`: 12 of 12 fail with the bug and pass with the fix.
- `python build_tasks.py --check`: 10 of 10, unchanged.
- `kaggle/official_verify.py --patch oracle` / `--patch null` on the hub tasks: 12 of 12 / 0 of 12 resolved.
- `python -m pytest -q tests`: 107 passed.

## Verdict

Ready to merge once CI is green.
