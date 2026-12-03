---
verdict: approve-with-nits
---
# PR private-60 review: weekly Kaggle GPU threshold (#59)

Reviewed 2026-11-26 against AGENTS.md, after merging `main` in (the README's generated ideas block conflicted;
regenerated with `analysis/research_ledger.py`, keeping main's next idea and this PR's ADR 0011 wording).

- **What it does:** AGENTS.md moves from a per-run yes to the weekly threshold of health-transformation-lab-nlp
  ADR 0011, which that repository's AGENTS.md already states: above the ~10-hour reserve floor a Kaggle GPU run may
  start without a fresh yes, one at a time after reading the quota; at or below the floor, and for every submission,
  the owner's explicit yes. Policy text only; nothing starts a run.
- **Tests:** full suite passes after the merge (421 passed, 4 skipped).
- **Nit:** the earlier review file was named for the issue (`pr-private-59-review.md`); this one is named for the PR,
  as the check requires.

Merged on the owner's instruction to merge the open PRs (2026-11-26).
