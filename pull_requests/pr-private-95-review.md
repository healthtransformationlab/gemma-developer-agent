---
pr: 95
branch: docs/94-by-name-edit-ast-check
title: "000 DOCS28: CPU estimate of by-name function replace plus ast.parse restore"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: original review (2026-11-21) plus an in-session merge check (2026-11-23)
verdict: approve-with-nits
---

# Private PR 95 review: by-name function replace + ast.parse estimate

Closes #94 (private). Range: `origin/main..docs/94-by-name-edit-ast-check`. Files:
`analysis/by_name_edit_ast_check.py` (new), `analysis/by_name_edit_ast_check.csv` (new),
`analysis/by_name_edit_ast_check_tasks.csv` (new), `tests/test_by_name_edit_ast_check.py` (new),
`docs/findings.md` (finding 15), `docs/superpowers/specs/2026-11-21-by-name-edit-ast-check-design.md`.

## Scans

- **Secrets:** none in the diff. Databricks credentials are environment-only at run time.
- **Real data:** temporary SQL downloads can hold task code; they are deleted after a successful run. Committed CSVs
  hold ids, codes, counts and booleans only.
- **Cost:** CPU / SQL warehouse only.

## Findings (verified)

- ✅ Failure kinds use `error_message` from span outputs (`not_found` / `ambiguous` / `other`); `other` includes
  budget-exhausted and missing mandatory arguments, which the finding names.
- ✅ By-name avoidable = failed ∧ single-function ∧ ≤80 lines (34 of 144 failures).
- ✅ Syntax breaks: 2 via in-memory replay on the last `read_file`; marked unknown when no prior read and no next
  command signal — not guessed.
- 🟡 Prior-file reconstruction only applies successful edits when `old_string` matches once; ambiguous prior history
  can leave `file_text_before` stale, so replay syntax checks are a lower bound.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ tests failed (no module) before the analysis script existed |
| CPU estimate labelled | ✅ finding 15 section title and body |
| Issue / branch / Closes | ✅ #94, `docs/94-by-name-edit-ast-check`, `Closes #94` |

## Checks

- `pytest -q tests/test_by_name_edit_ast_check.py`: 10 passed.
- Script download ~18 MB; temps deleted.

## Update 2026-11-23: brought up to date with main

The owner approved landing this PR (session of 2026-11-23). `main` was merged into the branch; history was not
rewritten. The one conflict was `docs/findings.md`: `main` had added findings 16 and 18 to 24 where this PR added
finding 15. `main`'s text is kept, and finding 15 now sits just before finding 14, matching the page's newest-first
order. Its text is unchanged. With finding 15 on `main`, the `by-name-edit` row in `analysis/ideas.csv` (which cites
"PR 95 / finding 15") stops pointing at a missing finding.

- `pytest -q tests` on the merged branch: 334 passed, 3 skipped.
- Nit: `main` already has two findings numbered 14 (function-scoped reads, and wrong-function edits); not changed here.
