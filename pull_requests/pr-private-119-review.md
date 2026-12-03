---
pr: 119
branch: chore/118-pr-review-merge-when-ready
title: "000 CHORE: copy HTL PR review and merge-when-ready process (#118)"
author: jcbowyer
reviewed_at: 2026-11-22
reviewer: in-session checklist (Superpowers review skills not dispatched; docs-only change)
verdict: approve
---

# PR Review: copy HTL PR review and merge-when-ready process

## Summary

Adds the health-transformation-lab-nlp create-pr / pr-review / rubric flow and the standing
merge-when-ready rule to this private competition repo. Reviews for private PRs use
`pr-private-<n>-review.md` so archived public `pr-<n>-review.md` files are not overwritten.
Owner asked to copy HTL NLP; that is the permission to land the rule-change exception for this PR.

## Scope of Change

- Files changed: 6 (+217 / -2)
- Areas touched: docs / agent workflow (`.claude/`, `AGENTS.md`, `CLAUDE.md`, `pull_requests/`)
- Commits: `32cb1f0` 000 CHORE: copy HTL PR review and merge-when-ready process (#118).
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| conventions / check | pending at review time; re-check before merge |
| check | pending at review time; re-check before merge |

## Secrets, Results and Claims Scan

- Secrets: clean (no credentials, tokens, or `.env`)
- Fabricated results: clean (no scores or resolve rates added)
- Organization claims: clean (cites HTL NLP as the process source only)

## Strengths

- Matches the owner's request to stop requiring a human merge approval on every ready PR
- Keeps GPU / publish / deletes / rule-change / hold exceptions
- Private review naming avoids the public/private PR number collision already documented in older reviews

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- This PR itself changes AGENTS.md merge rules; future rule changes still wait for the owner. Landing
  this one is covered by the explicit "copy health-transformation-lab-nlp" instruction.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| No secrets | yes | |
| No fabricated results | yes | |
| No organization claims without citation | yes | |
| Test first | n/a | process docs only |
| Competition rules win | yes | no submission layout change |
| GPU / paid compute | yes | exception kept |
| Spec for big changes | n/a | small chore; issue #118 has Done when |

## Test Coverage

No code tests; verification is the Done-when checklist on #118 (files present, naming documented,
AGENTS + CLAUDE updated).

## Verdict

approve — merge when CI is green on the latest commit.
