---
pr: 153
branch: docs/152-e4b-cpu-checks
title: "000 DOCS42: E4B CPU checks: compile check and self-check retry both fail their marks"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist against .claude/review-rubric.md (no reviewer subagent available in this session); findings traced against the code and CSVs
verdict: approve-with-nits
---

# PR Review: E4B CPU checks (broken patches and a self-check retry)

## Summary

Closes #152. This PR adds `analysis/e4b_failure_checks.py`, its tests and four tables, and records finding 26. On 19
recorded E4B runs with `verify_task` verdicts, a compile/import check catches 61 of 193 patches that errored before any
test ran (mark 60%: fail). Existing tests flag 207 of 474 failing patches (mark 30%: pass) and 9 of 67 solved ones (mark
10%: fail). Both idea rows are recorded as stopped. The marks were fixed in the issue before measuring, and the idea
rows were committed before measuring (`98e5694`).

## Scans

- **Secrets:** none. The diff names `KAGGLE_API_TOKEN`, `DATABRICKS_HOST` and `DATABRICKS_TOKEN` as variables only.
  No values, and no task text or code in the CSVs (ids, counts, codes and exception class names).
- **Fabricated results:** none. Every number in finding 26 names its runs (labels listed), the warehouse, and the
  CSV it comes from. C's numbers name the notebook or discussion they come from and are labelled as others' claims.
- **Organization claims:** none. Kaggle teams are cited by notebook ref or discussion id, as their posts describe them.

## Compliance

| Rule | Result |
|---|---|
| No secrets | ok |
| No fabricated results | ok: runs, CSVs and sources are named; it is labelled "CPU check on recorded runs, not a run of the change" |
| Test first | ok: `tests/test_e4b_failure_checks.py` covers the pure parts (strip, changed files, module names, compile, catch code, edit path, test-file rules, JUnit parsing, broken tests, idle budget, marks, reference split); 18 pass |
| Competition rules / GPU | ok: no agent package change, no GPU, Colab, kernel or submission; downloads only |
| Ideas ledger | ok: both rows say what they change, the failure they target and the mark that stopped them; `research_ledger.py` re-rendered README, html and xlsx; `test_research_ledger.py` expects `down` for both |
| Pre-registration | ok: marks in #152 before measuring; the reference control was added afterwards as a dated `Changed 2026-11-23` line and is labelled description in the finding |
| Commits | ok: imperative subjects, bodies say why, co-author trailer |
| Configuration | no settings change |

## Checks run

- `python -m pytest -q tests`: 374 passed, 3 skipped.
- `python analysis/research_ledger.py`: 66 ideas.
- Hand checks:
  - all 24 import catches, read from their error lines (sidecar not committed): each is a break the patch made;
  - the 67 runs the import check did not judge are all no-`.py`, scripts-only or new-file runs, with no base-import
    failure from our venvs;
  - patch sizes match the verdict CSVs for every run that has one (0 mismatches).

## Findings

- Blocking: none.
- 🔵 **The environment is ours, not the sandbox's.** Practice venvs come from each base commit's own requirements via
  uv, not the competition wheelhouse. On 4 tasks (32 runs) no test passed at the base commit. The finding gives B
  without them (solved 9 of 47, 19%), and the verdict is the same.
- 🔵 **Colab-verified runs.** `devset-e4b-all` and `devset-e4b-tests` take their verdicts from the Colab session's own
  `verify_task` (Python 3.13), not Kaggle. That is 5 of 193 broken runs and 43 of 742 B runs.
- 🔵 **Test files are picked with the hidden `test_patch`.** That stands in for the missing `PASS_TO_PASS`, as the
  issue says. An agent would have to find those files itself, so B's flag rate is an upper bound for a real agent.
- 🔵 **Nits in the script.**
  - `--skip-tests` still applies every run's patch, not only the broken ones: slower, not wrong.
  - `check_task` keeps a no-op branch (`if not is_broken and skip_tests: pass`).
  - `seconds_left` follows the `big_fix_precheck_runs.csv` precedent rather than a `_seconds` suffix.
