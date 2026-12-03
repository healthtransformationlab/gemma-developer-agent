# ADR 0005: both final picks are E4B entries

Date: 2026-11-25 · Status: accepted · Issue: #166

## Context

Each team selects two final submissions. The small-model bonus ($10,000) goes to the highest-ranking E2B or E4B entry
among them, and the main prizes go to the top three overall (`docs/rulebook-notes.md`). The plan picked one E4B entry
for the bonus and 31B-e8 (ref 58486057, 0.17) for the main prizes.

- **The other half decides.** The final standings score each selected entry on the other half of the hidden tasks, not
  the half the public leaderboard shows.
- **A public score is mostly luck.** The same unchanged E4B config has drawn 0.08, then 0.05 and 0.06
  (`analysis/e4b_public_notebooks.csv`). Twelve of our E4B runs on the same 23 tasks each solved 3 to 5, whatever the
  setup (finding 27).
- **The small-model field is level.** The host's standings of 2026-11-24 23:56 UTC put 2 teams at 0.12, 34 at 0.10, 178
  at 0.08 and 396 at 0.06; we were 858th of 1,419 at 0.05. Most of the top public scores are likely good draws of
  configs like ours.
- **The main prizes are out of reach.** 31B-e8 scores 0.17 against leaders at 0.24 or more, and nothing we have tested
  on the 31B moved the score clearly.

## Decision

The owner chose on 2026-11-25: **both final picks are E4B entries.**
- **Two chances.** Each selected entry gets its own score on the other half, so two E4B picks are two chances at the
  bonus.
- **Chosen by mean.** Both picks come from the E4B candidate with the higher mean over its scored public draws, because
  that half's tasks are different and a good public draw doesn't carry over. If that candidate has only one scored
  entry, the second pick is the best entry of the other candidate.
- **No 31B pick.** 31B-e8 is not picked.

## Consequences

- The bonus gets two independent chances instead of one.
- The main prizes get no entry. That costs little, because 31B-e8's chance of a top-three finish is very small.
- The remaining slots matter for two reasons: they add draws to the mean, and they give a second scored entry to pick.
- The reminders on 2026-12-01 and 2026-12-02 say to select two E4B entries.

## Revisit when

- A 31B entry scores at or near the main leaderboard's top three before 2026-12-02.
- The host says selected entries are scored differently from the rule above.
