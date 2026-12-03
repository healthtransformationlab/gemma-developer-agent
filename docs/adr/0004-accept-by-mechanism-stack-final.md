# ADR 0004: accept changes by mechanism, stack them into one final candidate

Date: 2026-11-23 · Status: accepted · Issue: #122

## Context

Our tests can only see large effects. A practice comparison of 25 to 129 paired tasks needs a difference of about 5
tasks to clear an exact McNemar test, and one leaderboard score varies by about ±3 of the 58 public tasks (identical
public files have scored 0.13 and 0.22 on two accounts; analysis/public_notebook_ideas.csv). A real gain of 1-2
hidden tasks, which is what most single changes are worth, is invisible to every test we can run.

The cross-set view (README "Across task sets", PR 117) shows the consequence: every idea that was run on two task
sets gave different directions on them (the /tmp scratch fix: practice 31 to 36, our 25 tasks 17 to 14; 50 calls:
our 25 tasks 17 to 16, hard 36 11 to 14). Most "no difference shown" verdicts therefore mean "too small to see",
not "no effect". Only the comparison of our agent with the public bundle was run on all three sets and the
leaderboard.

What can be measured well is a change's mechanism: whether the right file is found more often (find.py fallback:
top-5 recall 69 to 88 of 129, finding 16), whether calls or seconds are saved (findings 14 and 18), whether refused
writes fall (113 to 24, E10).

## Decision

1. A change is accepted when it measurably improves what it targets (files found, calls freed, seconds saved, edits
   applied, refused writes) and a harm check finds no measurable cost (tasks it would mislead, solved paths it would
   interrupt, seconds added). Solve counts on one task set are recorded but do not accept or reject a change of 1-2
   tasks.
2. Accepted changes are stacked into one final 31B candidate on top of the time-safe base (32 calls, 6 minutes, ref
   58685342), as ADR 0002 allows for the final candidates.
3. The stack is run once on Colab on all three task sets (practice 129, our 25, hard 36) against 31B-e8-fix, to look
   for tasks it loses that the base solved. A loss seen on more than one set is investigated before submitting; gains
   on one set prove nothing on their own.
4. The final 31B entry must finish on the leaderboard twice (ADR 0003) and score at least 0.17 on each draw.
5. The small model gets two entries, and one day before December 2 is kept spare for late scores.

## Consequences

- Small real gains can be kept instead of discarded as "no difference".
- Each change needs a mechanism check and a harm check written before it is built, so a rule is accepted for a reason
  that can be counted.
- A wrong mechanism (one that improves its measure without helping) can enter the stack; the all-sets Colab run and
  the two leaderboard draws are the guard against a stack that is worse overall.

## Revisit when

- The stack loses tasks the base solved on more than one task set.
- A leaderboard draw of the stack times out, or scores below 0.15.
