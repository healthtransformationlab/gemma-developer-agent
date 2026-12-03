# Private PR 7 review: the findings page on the 76 passable tasks

Refs #5 (private). Range: `origin/main..docs/5-findings-recount`. Two files: `docs/findings.md`, `README.md`.

## Scans

- **Secrets:** none. **Real data:** none. **Organization claims:** the host is quoted from its forum replies, cited.

## Findings (verified)

- 🔵 Nit: every changed number comes from the analysis session's recount (MLflow run "analysis | root cause 2026-11-17", `tables/numbers.json`, `tables/task_passable.csv`, `tables/profile/`), not re-derived here; the passable count (74 from `devset_controls.csv` plus requests_7309 and requests_7315 solved by the 31B) was checked here.
- 🔵 Nit: finding 5 is now marked as resting on the earlier 99-task list and to be redone before use.

## Compliance

| Rule | Result |
|---|---|
| No number is a result until a run produced it | ✅ sources named; finding 9 labelled a pilot |
| Others | n/a: documentation only |

## Checks

`python -m pytest -q tests`: 101 passed, 1 skipped.

## Verdict

Ready to merge.
