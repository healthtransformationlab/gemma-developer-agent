# Review: weekly Kaggle GPU threshold (#59)

## What changed
- AGENTS.md: per-run Kaggle yes → weekly threshold (above ~10h reserve floor, runs may start; at/below floor and for submissions, yes required). Cites nlp ADR 0011.
- `research_ledger.py` BLOCKED_GPU wording + README Ideas line.
- Test asserts weekly threshold + ADR 0011.

## Risk
Policy only. Does not start GPU runs. Depends on nlp #886 / ADR 0011 landing (or already describing the same rule).
