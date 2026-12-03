# CLAUDE.md

@.conventions/AGENTS-common.md
@AGENTS.md

The shared rules apply first, then this repository's own. Branch `<type>/<issue>-<slug>`, PR `Closes #<issue>`,
review file in `pull_requests/pr-private-<n>-review.md`. The competition's own rulebook (`docs/rulebook-notes.md`)
is authoritative for anything about the submission.

## Workflow: PRs (from health-transformation-lab-nlp)

| Stage | Tool | Output |
|-------|------|--------|
| Open a PR | `/create-pr` (checks, opens the PR with `Closes #<issue>`, reviews it) | PR + `pull_requests/pr-private-<n>-review.md` |
| Before merge | `/pr-review <n>` (rubric in `.claude/review-rubric.md`) | `pull_requests/pr-private-<n>-review.md` |
| Merge | AGENTS.md standing rule: merge when CI green, no conflict, review nothing-blocking | merged, unless an exception applies |

## Times

When you tell the owner a time, in chat, in a status cell or in a message, write it in 12-hour form with AM or PM, in
UTC with Central time beside it: "12:02 AM UTC (6:02 PM Central)". The owner asked for this on November 17, 2026
("give all utc times in am pm all chats"). Files, logs, tables, commit messages and code keep ISO 8601 UTC.
