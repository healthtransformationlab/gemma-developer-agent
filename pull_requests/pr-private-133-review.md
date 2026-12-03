---
pr: 133
branch: feat/132-31b-lean-bundle
title: "000 US: 31B-lean bundle, context discipline from the output-token finding"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (findings traced against the package files, the build output and the turn export by the authoring agent)
verdict: approve
---

# PR Review: 31B-lean bundle, context discipline from the output-token finding

Closes #132. Files: `agents/31b_lean/package/` (8 submission files), `agents/31b_lean/build.py`,
`analysis/turn_output_tokens.py` and `.csv`, `tests/test_31b_lean_build.py`, `docs/findings.md` (finding 24),
`analysis/ideas.csv` (lean-context-bundle), `analysis/steering.csv`, `tests/test_research_ledger.py`, rebuilt
`README.md`, `analysis/ideas.xlsx`, `analysis/ideas.html`.

| Check | Result |
|---|---|
| Tests first: the build tests failed (no build.py) before it was written | ok |
| The zip is reproducible (fixed timestamps, sorted, no bytecode); two builds give sha256 8aa6ec51820dbaf3... | ok |
| The package differs from the 31B-c32t6-locator package (ref 58752620) only in: removed unused tool, skill and analyzer files; the one-sentence rule; 34 calls and 7 minutes | ok |
| Every removal is backed by a count: search_similar_code 0 calls in 294 runs; pipeline-doctor never loaded; analyzer off since 31B-c | ok |
| Finding 24 is labelled a CPU estimate; it names the approximation (3.6 characters a token) and the unknown (whether narration carries reasoning) | ok |
| ADR 0002 and 0004: bundled changes for a final candidate; mechanism (tokens a turn, seconds) to be confirmed on a model run | ok |
| Allowed extensions only (.yaml, .md, .py); no symlinks; 22 KB | ok |
| `python -m pytest -q tests`: 324 passed, 3 skipped | ok |

## Findings, not blocking

- The leaderboard entry for this package needs the owner's yes (given in session on 2026-11-23 for the 2026-11-24 slot);
  merging this PR does not submit anything.
- A Colab run on the three task sets should confirm tokens a turn fall and solves hold before the second draw.

## Verdict

Approve. Merge when CI is green.
