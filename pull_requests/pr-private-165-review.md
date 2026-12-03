---
pr: 165
branch: docs/164-missing-test-libraries
title: "000 DOCS: record why 21 practice tasks can't pass, and rule out the env-fix skill"
author: jcbowyer
reviewed_at: 2026-11-25
reviewer: in-session checklist (table rebuilt from each source; counts checked by the test; the harness code and README read for where grading runs; tests run)
verdict: approve
---

# PR Review: record why 21 practice tasks can't pass, and rule out the env-fix skill

## Summary

Closes #164. It records the cause of 21 of finding 2's 55 reference failures: two test libraries the grader doesn't
install. It also adds the public env-fix skill to the idea ledger as ruled out on CPU, with the reason.

## Checks

- **The cause.**
  - The 21 tasks are those whose hidden `test_patch` imports `inline_snapshot` or `dirty_equals`.
  - Neither library is in the competition's 124-wheel folder or in `docker/Dockerfile.sandbox`'s pip line.
  - The fast path of `sandbox/setup.py` reads no requirements files.
  - A scan of every import in the 129 test patches, against that set, finds only these two. One more name, `scripts`,
    is fastapi's own folder; it isn't counted.
- **The record.**
  - 142 recorded task runs on the 21, from the 39 runs' per-task `result.json` files, and 0 solved; 257 of 866 on the
    other tasks.
  - All 21 fail the reference fix in health-transformation-lab-nlp's `devset_controls.csv`.
  - The test asserts the row count, the totals and the reference column.
- **Where grading runs.** swegemma's `verify_task` starts a new sandbox. HARNESS_README section 8.2 calls it a fresh
  Container B, and it resets `*.pth` and `sitecustomize.py` among protected files. So a skill writing into the agent's
  sandbox can't change a grade.
- **The hidden tasks.** Finding 2 already cites the host's statement that every hidden reference fix passes.
- **No competition data committed.** The table holds task ids, module names and counts only.
- `pytest -q tests`: 385 passed, 3 skipped. `README.md`, `analysis/ideas.html` and `analysis/ideas.xlsx` were rebuilt
  by the ledger script, not edited by hand.

## Findings

- Blocking: none.
- Nit: the per-run counts come from downloaded `result.json` files in a scratch folder. The Unity Catalog trace tables
  hold the same runs, but the warehouse refused queries during this work, so the count wasn't cross-checked there.

## Verdict

**approve**
