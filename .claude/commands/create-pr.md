---
description: Check the branch, open a PR against main, and review it with the shared rubric
argument-hint: "[title] (default: from the commits)"
---

Open a pull request for the current branch, then review it. Follow `.claude/review-rubric.md`.

## 1. Pre-flight (stop and report if any fails)

- Not on `main`; working tree clean; branch pushed (`git push -u origin <branch>`).
- The branch belongs to an issue (AGENTS.md / AGENTS-common, "Branches and issues") and is named
  `<type>/<issue>-<slug>`. On an agent session's `claude/*` branch: open (or find) the issue first,
  then `git checkout -b <type>/<issue>-<slug>` and push that; CI fails a PR from `claude/*`.
- `git fetch origin main` and merge it in if the branch is behind (merge, don't rebase a shared branch).
- Run the rubric's three scans (secrets, fabricated results, organization claims) on
  `origin/main..HEAD`. Any hit stops here: fix it first.
- Run `pytest -q` on tests touched by the diff (or the narrow suite that covers the change).
- Dry-run numbers in docs are labelled simulated; new scores name the run that produced them.

## 2. Open the PR

Title: `$ARGUMENTS`, or a short imperative summary of the commits. Body:

```markdown
Closes #<issue>

## What changed
<bullets by area: what and why>

## Verification
- <commands run and their results>
- <what was not run and why>

No credentials or fabricated results are committed.
```

End the body with the attribution lines the session asks for. Create it with the GitHub tools.

## 3. Review it

Run the `/pr-review` flow on the new PR number, write `pull_requests/pr-private-<n>-review.md` and
commit it to the PR's branch **before treating CI as green** — workflow `PR review file` fails until
that file exists with `verdict: approve` or `approve-with-nits` (#120).
If the verdict is request-changes, fix the 🔴 findings on the branch, push, and re-review.
Report the PR link and the verdict.

## 4. Merge when ready

Follow AGENTS.md "An agent merges its own PR when it's ready": every check green on the latest
commit, no merge conflict, and `pull_requests/pr-private-<n>-review.md` finds nothing blocking —
unless an exception there applies (GPU / publish / deletes / rule changes / hold).
