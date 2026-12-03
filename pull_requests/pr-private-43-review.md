# Private PR 43 review: below the top 10%, new ideas come first

Closes #42 (private). Range: `origin/main..docs/42-new-ideas-below-top-10`. Two files: `AGENTS.md`,
`tests/test_submission.py`.

## Scans

- **Secrets:** none. **Real data:** none. **Organization claims:** none.

## Findings (verified)

- 🟡 **The line was re-read for this PR.** First draft used the November 16 download from the plan (635 of 5,896 at
  0.20 or above). The owner asked why it was not read now; a fresh public board was pulled at 5:16 AM UTC on
  November 19, 2026 (11:16 PM Central on November 18) via Kaggle's `GetLeaderboard` for competition 149921: 6,107
  teams, 692 at 0.20 or above, score at rank 611 still 0.20, our 0.17 at ranks 1,870–2,972 (`jcblearning` at 2,966).
  The section's example now uses that download. CSV download from the page still needs a logged-in session; this
  count is from the same JSON the page uses.
- 🟡 **This repository's plan does not hold our 0.17.** The section tells a session to write the line beside our best
  score in `docs/leaderboard-plan.md`; that file here stops before 31B-e8's score (ref 58486057), which the README,
  `analysis/ideas.csv` and the public repository's plan have. The first session to follow the rule adds it.
- 🟡 **Open work the rule sorts, for the owner to confirm.** 31B-g (private PR 41) is a new mechanism (state on disk,
  the repository's tests after every edit) stacked with a budget change, which the owner decided is one entry; the
  rule does not stop it. Private PR 39 (every failed practice patch labelled from the verifier) is trace reading and
  names no idea, so under this rule it waits until an idea needs it.
- 🔵 Nit: the test holds the section's words in place. Whether a session follows them shows only in its status to the
  owner, which the last bullet asks for.
- 🔵 Nit: the rule is in this repository's `AGENTS.md` only. A session working in the public repository
  (`healthtransformationlab/gemma-developer-agent`) does not load it.

## Compliance

| Rule | Result |
|---|---|
| No number is a result until a run produced it | ✅ 0.17 names its ref; the line names its download and date |
| The competition's rules win | ✅ restated in the section |
| GPU: the owner's explicit yes | ✅ restated in the section; the GPU section is untouched and its test passes |
| One change per entry, final candidates stack (ADR 0002) | ✅ tweaks go in only inside a stacked candidate |
| Three tasks or a repeat (#142) | ✅ the section's meaning of "new" is that rule |

## Checks

`python -m pytest -q tests`: 151 passed, 5 skipped. The new test failed before the section was written and passes
with it.

## Verdict

Ready to merge once the owner has read the wording.
