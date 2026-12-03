---
pr: 163
branch: docs/162-e4b-solve-matrix
title: "000 DOCS: record what 12 E4B runs on the same 23 tasks say (finding 27)"
author: jcbowyer
reviewed_at: 2026-11-25
reviewer: in-session checklist (table rebuilt from each source; counts checked by the test and by SQL; tests run)
verdict: approve
---

# PR Review: record what 12 E4B runs on the same 23 tasks say (finding 27)

## Summary

Closes #162. It records finding 27, a per-task solve table across all 12 E4B runs on the same 23 development tasks, and
the table's sources. It also notes that E19 and E20 are now loaded into the Unity Catalog trace tables.

## Checks

- **Sources.**
  - 7 runs come from health-transformation-lab-nlp's committed run tables. Only those covering all 23 tasks are kept.
  - 3 runs come from Unity Catalog trace tags (`devset-e4b-all`, `-colab-l4`, `-tests`), which have no committed table.
  - 2 runs come from this repo's `analysis/runs/` (E19 and E20).
- **Counts.**
  - Each run's solved count is limited to the 23 tasks. The November 10 run covered 40 tasks and solves 3 of these 23.
  - E20 ran 20 tasks. Its 3 unreached tasks are left blank, not counted as unsolved.
- **The finding's numbers.**
  - 9 tasks were ever solved and 14 never; fastapi_14301 was solved 12 of 12 times; runs solve 3 to 5.
  - The test asserts all of these against the table.
- **The ceiling claim.** 9 of 23 is labelled as the upper bound with a perfect pick, and the finding says why it isn't
  a slot candidate: finding 26 found no selector.
- **Load.** Unity Catalog SQL after the load shows `devset-e4b-nothink` with 23 traces (4 solved) and
  `devset-e4b-pub-k` with 20 traces (4 solved).
- `pytest -q tests`: 382 passed, 3 skipped.

## Findings

- Blocking: none.
- Nit: three of the runs are read from trace tags, not committed tables. The sources file says which.

## Verdict

**approve**
