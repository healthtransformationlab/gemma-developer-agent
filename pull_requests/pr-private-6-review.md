# Private PR 6 review: what the November 16-17 runs found

Closes #5 (private). Range: `origin/main..docs/5-findings`. Two files: `docs/findings.md` (new), `README.md` (a section and a table row). Named `pr-private-6` because `pr-6-review.md` is the public repository's PR 6 (the stopgap rule of private PR 2 until the owner picks one).

## Scans

- **Secrets:** none.
- **Real data:** none; task ids of the competition's public practice set and counts.
- **Organization claims:** none. The host's statement is cited to its forum topic.

## Findings (verified)

- 🟡 Should fix (not blocking): finding 5 rests on the Databricks assistant's join, which is not in a repository. Its numbers (29 of 70; 62%, 39%, 7%) are quoted as that analysis gave them and labelled as such; they should be re-derived into a committed table when the split by what was run is done.
- 🔵 Nit: finding 1's paired counts come from the analysis session's MLflow run, not a committed table; the per-agent totals (32 and 36) were re-derived here from the results datasets.
- 🔵 Nit: finding 2 cites `devset_controls.csv` on a branch whose PR (#853) is not merged yet.

## Compliance

| Rule | Result |
|---|---|
| No number is a result until a run produced it | ✅ each number names its run or table; findings 1-6 are counts after the runs, said so |
| Label simulated output | ✅ nothing simulated |
| Commits | ✅ |
| Others | n/a: documentation only |

## Checks

- `python -m pytest -q tests`: 101 passed, 1 skipped.

## Verdict

Ready to merge. Documentation only; it changes no agent file and starts no run.
