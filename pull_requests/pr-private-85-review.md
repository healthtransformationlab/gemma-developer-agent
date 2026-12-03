
# PR 85 review: record the November 21 notebook repeats and queue the exp025 comparison

Closes #84. Branch `docs/84-public-notebook-repeats`. Files: `analysis/public_notebook_ideas.csv`, `analysis/ideas.csv`,
`analysis/steering.csv`, `analysis/research_ledger.py`, `tests/test_research_ledger.py`, `README.md` and
`analysis/ideas.xlsx` (both rebuilt).

| Check | Result |
|---|---|
| Every score has a source: the notebook, and the submission ref where the notebook gives one (56914872, 58210295, 58392595) | ok |
| Scores read second-hand are labelled as such: `baseline-024-repeat` was read through the Same Bytes notebook; `patchsmith-v5-repeat` says the account's 0.17 and 0.20 are not shown to be the unchanged bundle | ok |
| No notebook's number becomes our verdict: the four rows are `direction` noise, and no idea's verdict changes (the verdict table in the tests is unchanged except for the new row, untested) | ok |
| The new idea is a GPU run and does not start: `--next` names it and prints the GPU wait | ok |
| Pins: the pool's own test forbids `is_pinned` true, so a direction in `steering.csv` carries it; the issue records the change with a dated line rather than a rewrite | ok |
| Tests first: the new tests (`test_the_exp025_comparison_is_the_newest_direction_and_waits_for_the_owners_gpu_yes`, `test_the_notebooks_read_line_names_both_readings`) and the verdict table failed before the data change; `pytest -q tests` 170 passed, 3 skipped after | ok |
| Generated files rebuilt by their script, not edited by hand | ok |
| ASCII only in the CSV files, as before; both CSVs round-trip through `csv` unchanged apart from the new and edited rows | ok |
| Branch `<type>/<issue>-<slug>`, `Closes #84`, title key `000 DOCS24` | ok |
| No secrets, real data or task text | ok |

## Findings, not blocking

- **The other five directions stay.** After this round, `forced-test-before-submit` is next again. ResearchForge already ran it
  twice (R1 ended in a kernel error after 2 minutes; R2 packaged a zip in 35 seconds and was never scored), and E8 (36 to 35
  on 129 practice tasks) and the open 31B-e8-fix-tests work (#76) cover the same mechanism. Whether to keep that direction is
  the owner's call.
- **Conflicts likely with open PRs 62 and 75**, which also change the ideas files; `ideas.xlsx` is binary and is best
  rebuilt with `python analysis/research_ledger.py` after a merge rather than merged by hand.
- **The leaderboard rule may be too lenient.** `NOISE_TASKS = 2` treats a gap of more than two tasks between our draws as a
  verdict. Identical files drew 0.13 and 0.22 (about 5 tasks apart), and the binomial spread of one 58-task draw at 0.17 is
  about 3 tasks. Changing the rule needs its own spec; this PR only records the evidence.

## Verdict

Ready to merge once CI is green. It records evidence and queues a run that still needs the owner's yes; it starts nothing.
