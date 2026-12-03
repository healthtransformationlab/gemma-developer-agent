---
pr: 123
branch: docs/122-accept-by-mechanism
title: "000 DOCS25: ADR 0004, accept changes by mechanism and stack them into one final candidate"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (findings traced against the ADR text and its sources by the authoring agent)
verdict: approve
---

# PR Review: ADR 0004, accept changes by mechanism, stack them into one final candidate

Closes #122. Branch `docs/122-accept-by-mechanism`. Files: `docs/adr/0004-accept-by-mechanism-stack-final.md` (new),
`docs/adr/README.md` (an index of the four decision records).

| Check | Result |
|---|---|
| Follows `docs/adr/template.md`: Context, Decision, Consequences, Revisit when | ok |
| Every number cites its source: findings 14, 16, 18, E10, README "Across task sets", refs 58685342, ADR 0002, 0003 | ok |
| Consistent with ADR 0002 (stacked finals) and ADR 0003 (finish twice); adds the 0.17 floor and the all-sets Colab check | ok |
| States what it costs: a wrong mechanism can enter the stack; the guard is the all-sets run and two draws | ok |
| No run, no submission, no change to any agent package | ok |
| `python -m pytest -q tests`: 260 passed, 3 skipped | ok |

## Verdict

Ready to merge once CI is green. It records a decision the owner asked for on 2026-11-22.
