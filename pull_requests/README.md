# pull_requests/

Reviews from `/create-pr` and `/pr-review` land here. The rubric is `.claude/review-rubric.md`:
Superpowers code-review skills (or the same checklist in-session), verified findings only, and a
mandatory secrets, fabricated-results and organization-claims scan. Reviews are committed, so each
PR's review stays with the history.

## Naming

- **Private PRs in this repo:** `pr-private-<n>-review.md` (GitHub PR number `n`).
- **Before a PR exists:** `<branch-slug>-review.md`.
- **Archived public-repo reviews:** many files named `pr-<n>-review.md` were copied from
  `gemma-developer-agent` and must not be overwritten. Always use the `pr-private-` prefix for new
  reviews of this repository's pull requests.

Re-review overwrites the same `pr-private-<n>-review.md`.

## CI

Workflow **PR review file** runs `python .github/scripts/check_pr_review.py` on every pull request.
It fails when the file is missing or `verdict` is not `approve` / `approve-with-nits`. Tool branches
(`dependabot/`, `renovate/`, `kaggle-results/`) skip the check.
