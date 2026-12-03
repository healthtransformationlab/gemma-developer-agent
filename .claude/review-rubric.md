# PR review rubric (shared by /create-pr and /pr-review)

Copied from health-transformation-lab-nlp's `/create-pr` review flow (Superpowers code-review
skills, verified findings only, mandatory secrets scan), adapted for this competition-entry
repository. Rules from `.conventions/AGENTS-common.md`, `AGENTS.md` and `CLAUDE.md`.

## How the review runs

1. **Range.** `BASE_SHA` = merge base with `main`; `HEAD_SHA` = branch head. Review only
   `BASE_SHA..HEAD_SHA`. Leave out generated binary noise from line counts (`*.xlsx`, large
   screenshots) but still scan text diffs.
2. **Scans, before any reading for style.** Run all three on the diff:
   - **Secrets:** keys, tokens, passwords, credentialed URLs, `.env` content, Kaggle API tokens,
     Databricks/Azure/AWS/Hugging Face tokens. Any real credential is 🔴 Blocking. The Kaggle
     token lives in the Kaggle account and a GitHub environment secret, never here.
   - **Fabricated results:** a resolve rate, leaderboard score, or interval presented as a result
     without naming the run that produced it (`results/<run>/`, a UC label, or a cited public
     source). Dry runs and samples of two tasks must be labelled as such. Unlabelled is 🔴 Blocking.
   - **Organization claims:** text describing any organization's plan, study, finding or
     partnership without a citation (`AGENTS-common` ground rules). 🔴 Blocking.
3. **Reviewer.** Use Superpowers `requesting-code-review`: a read-only reviewer subagent over the
   range, with this rubric, `AGENTS.md` and `CLAUDE.md` appended to the requirements. If those
   skills are unavailable, the session agent does the same checklist itself and says so.
4. **Verify.** Use Superpowers `receiving-code-review` (or the same agent): reproduce or trace each
   finding against the code before writing it down. Drop what doesn't survive. Severity:
   Critical → 🔴 Blocking, Important → 🟡 Should fix, Minor → 🔵 Nit.
5. **Checks.** Read CI on `HEAD_SHA` (`conventions`, `check`, and any other required runs). Run
   locally what is cheap and relevant: `pytest -q` on touched tests under `tests/`.

## Repo rules (the compliance table)

| Rule | What to check |
|---|---|
| No secrets | Scan result above |
| No fabricated results | Scan result above; figures name their run / source |
| No organization claims without citation | Scan result above |
| Test first | Every behaviour change has a test that would have failed before it |
| Competition rules win | Declarative YAML only; allowed extensions; no symlinks; under 3 GiB; one base model (`docs/rulebook-notes.md`) |
| GPU / paid compute | No Kaggle GPU or other billed run started from this PR without the owner's explicit yes in that session |
| Ideas ledger | A new idea row has what it changes, the failure it targets, and the result that would stop it |
| Cross-set cells | Paired cells share one task count, or are marked `unfinished (n of N)` with no arrow |
| Spec for big changes | A dataset, metric, rule or workflow change has a `specs/NNN-*/` entry when required by AGENTS-common |
| Commits | Imperative subject, body says why, co-author trailer when an agent wrote it |
| Configuration | New or changed settings are declared once; the PR says which environments change |
| Secrets register | A credential made, rotated or newly used is in `ops/secrets_register.yaml` when that file applies; no values anywhere |

## Output

Write `pull_requests/pr-private-<n>-review.md` (or `pull_requests/<branch-slug>-review.md` before a
PR exists), overwriting any earlier review of the same private PR. Use the `pr-private-` prefix so
archived public-repo reviews named `pr-<n>-review.md` in this folder are not overwritten.

```markdown
---
pr: <n>
branch: <branch>
title: "<PR title>"
author: <login>
reviewed_at: <YYYY-MM-DD>
reviewer: superpowers requesting-code-review subagent + coordinator verification
verdict: approve | approve-with-nits | request-changes
---

# PR Review: <title>

## Summary
<3-6 sentences: what it does, whether it works, the verdict and why>

## Scope of Change
- Files changed: N (+A / -D)
- Areas touched: agent / prompts / analysis / docs / tests / paper
- Commits: <sha> <subject>, one per line
- Range reviewed: `BASE..HEAD`

## CI Status
| Check | Status |
|---|---|

## Secrets, Results and Claims Scan
<result of each scan; "clean" or the findings>

## Strengths

## Findings
### 🔴 Blocking (Critical)
### 🟡 Should fix (Important, non-blocking)
### 🔵 Nits / suggestions (Minor)
<each: file:line, what's wrong, how it was verified, the fix>

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|

## Test Coverage
<what's tested, what isn't, what was run locally>

## Verdict
<approve / approve-with-nits / request-changes, and what must change first>
```

Commit the review file on the PR's branch so the record stays in git; don't post it to GitHub as a
comment unless asked. It must pass the same scans: no secrets or fabricated numbers in it.
