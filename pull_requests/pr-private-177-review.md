---
verdict: approve
---
# PR private-177 review: approvals need the owner's PIN or access-controlled topics (#176)

Reviewed 2026-11-26 against AGENTS.md and `.claude/review-rubric.md`.

- **The hole:** a reply `<action_id> yes` on the ntfy reply topic ran a Kaggle GPU run or a competition submission,
  and the id was in the notification's Yes button. ntfy.sh topics are public by name, so anyone reading the main topic
  could approve; AGENTS.md requires the owner's own yes for both.
- **The fix, fail closed:** a yes runs only if `NTFY_TOKEN` is set (access-controlled topics; sending and listening
  send the token, and the one-tap Yes button carries it) or the reply carries `APPROVAL_PIN`
  (`<action_id> yes <PIN>`). Neither set: every yes is refused (`ignored:no-auth-configured`). A wrong PIN burns the
  request (`ignored:bad-pin`), so it can't be guessed repeatedly; the PIN is compared in constant time and never
  appears in a notification, the log or the repository. In PIN mode the notification has only a No button and says
  how to reply.
- **Tests first:** five new tests (no auth refused; PIN right, missing and wrong; token mode; PIN mode notification;
  token on the button) failed before the fix; the full suite passes.
- **Owner action:** set `APPROVAL_PIN` (or `NTFY_TOKEN` with reserved topics) where the listener runs, or approvals
  will be refused, which is the safe default.

Nothing blocking. Merges when green (owner, 2026-11-25: merge when green).
