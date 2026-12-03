# PR 79 review: bring the docs work done in the public repo by mistake into private

Closes #78. Reviewed by the author's session; no second reviewer.

## Findings

Nothing blocking.

- **Scope:** three files merged (`README.md`, `docs/leaderboard-plan.md`, `tests/test_leaderboard_plan.py`), the rest
  added. No file private had is removed.
- **Merge:** three-way against the public file as of 2026-11-16 (7252868). Conflicts were the same lines at an older
  state on the private side (31B-public "pending", the queued check); the later public wording won.
- **Checks:** `pytest -q tests`: 167 passed, 4 skipped.
- **Not checked:** how the README renders on GitHub; the architecture page in a browser.
- **Numbers:** none new. Every figure comes from the public PRs it was merged in, which cite their runs.
