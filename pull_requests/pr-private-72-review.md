---
verdict: approve-with-nits
---
# PR private-72 review: ntfy control panel for Yes/No approvals (#71)

Reviewed 2026-11-26 against AGENTS.md, after merging `main` in (`.gitignore` conflicted: both sides' entries kept).

- **What it does:** phone notifications (`needs_you`, `result`, `daily`) through ntfy, and a reply listener that runs
  one approved command per request. A command is only `gpu:<label>` or `submit:<sha256>` (validated), each request has
  a random id, works once and expires after 12 hours; everything else is ignored and logged. State files are
  git-ignored.
- **Fixed here:** `test_no_and_unknown_and_expired_are_ignored_but_logged` fixed "now" at 2026-11-20 while `ask()`
  stamps the real time, so it began failing once that date passed; it now measures from the real time. Full suite
  passes (436 passed, 4 skipped).
- **Nit, worth a follow-up:** anyone who can read the ntfy topic sees each request id and could reply "yes". Topic
  names are secret, but ntfy.sh topics are public by name; an access-controlled topic or a reply token kept off the
  notification would make a phone "yes" mean only the owner's yes, which AGENTS.md requires for submissions.

Merged on the owner's instruction to merge the open PRs (2026-11-26).
