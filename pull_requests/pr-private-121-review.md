---
pr: 121
branch: ci/120-require-pr-private-review
title: "000 CHORE: CI requires pr-private review with passing verdict (#120)"
author: jcbowyer
reviewed_at: 2026-11-22
reviewer: in-session checklist (Superpowers review skills not dispatched; CI/docs change)
verdict: approve
---

# PR Review: CI requires pr-private review with passing verdict

## Summary

Adds a required workflow that fails unless `pull_requests/pr-private-<n>-review.md` exists on
the PR head with `verdict: approve` or `approve-with-nits`. Tool branches stay exempt. Unit tests
cover the gate. This is the CI half of the process copied from HTL NLP so reviews cannot be skipped.

## Scope of Change

- Files changed: 6 (+195 / -1) plus this review
- Areas touched: `.github/` workflow + script, `tests/`, AGENTS / pull_requests docs, create-pr command
- Commits: `8941262` 000 CHORE: CI requires pr-private review with passing verdict (#120).
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| conventions / check | re-check after this review lands |
| PR review file | must pass once this file is on the branch |

## Secrets, Results and Claims Scan

- Secrets: clean
- Fabricated results: clean
- Organization claims: clean

## Strengths

- Closes the gap where agent instructions alone did not force a stored review
- `request-changes` keeps CI red until re-review
- Exempts dependabot / renovate / kaggle-results

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- First push of a PR will stay red until the review commit lands; that is intended.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| No secrets | yes | |
| No fabricated results | yes | |
| Test first | yes | `tests/test_check_pr_review.py` (7) |
| GPU / paid compute | yes | no run started |
| Spec for big changes | n/a | chore with issue #120 Done when |

## Test Coverage

`pytest -q tests/test_check_pr_review.py` → 7 passed locally. Script smoke: missing → exit 1;
`pr-private-119-review.md` → exit 0.

## Verdict

approve — merge when CI is green on the latest commit (including **PR review file**).
