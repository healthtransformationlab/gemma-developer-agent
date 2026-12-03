# 001 tasks

## US1 (#179): scout

- [x] T1 Fixtures: two pulled notebooks (the `FILES` JSON and `write_text` patterns), a small-model `leaderboard.csv`, a main-board CSV.
- [x] T2 Failing tests: `parse_claimed_score`, `extract_settings` (both patterns), `line_10pct`, new-config and above-best flags, idempotent scan with a fake client, missing token stops at once.
- [x] T3 `analysis/scout_settings.yaml` and `analysis/idea_scout.py scan`.
- [x] T4 First real scan; commit `leaderboard_line.csv` and `scouted_notebooks.csv`.

## US2 (#180): package and CPU test

- [x] T5 Failing tests: `extract_files` (both patterns), unsupported notebook, `write_package`, `check_package` (allowed files, byte-identical build, compiler where installed).
- [x] T6 `analysis/idea_package.py`, writing `agents/public/<slug>/` (package, `build.py`, `SOURCE.md`) and filling `is_compiled`.

## US3 (#181): steering and brief

- [ ] T7 Failing tests: `promote` adds `scout-<slug>` to `steering.csv` and `public_notebook_ideas.csv` once; `daily_brief.scout_line`.
- [ ] T8 `idea_scout.py promote` and the brief line; point the owner's daily scheduled task at `scan` then `promote`.
