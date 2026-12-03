# ADR 0003: a final 31B entry must have finished on the leaderboard twice

Date: 2026-11-22 · Status: accepted · Issue: #104

## Context

The same 31B-e8 package that scored **0.17** as ref **58486057** was submitted again unchanged as
ref **58575084** and ended with "Your submission notebook exceeded the allowed runtime". A later
50-call variant (ref **58622854**) timed out the same way. One finished score therefore does not show
that an identical zip will finish again under the host's 12-hour notebook limit.

ADR 0002 already says finals are chosen on reproducibility, running time and failure modes, not on
one public score. The November 19–21 timeouts make that concrete for the 31B: a candidate can pass
once and still be unsafe to ship as the last entry.

## Decision

- **A final 31B entry is accepted only after it has finished on the leaderboard twice** on our
  account (two COMPLETE draws, each with a public score). One finish plus one timeout is not enough.
- **A timeout does not count as a finish.** Refs 58575084 and 58622854 stay evidence that the budget
  was too high, not as second draws of the score.
- **Budget cuts made to finish** (for example 32 calls and 6 minutes, ref 58685342) still need a
  second finished draw of that same package before they can be the final entry.
- **Unchanged:** ADR 0002's stack rule and the one-change rule for ordinary slots.

## Consequences

- **Easier:** we do not lock the last slot on a setup that has already timed out once in identical
  form.
- **Harder:** each finalist spends two pending slots (or two serial submissions) before it can be
  named final; wall hours on the host matter as much as the point estimate.
- **The ideas ledger** records time-safe budgets under `time-safe-settings`; the experiment ledger
  keeps the refs (L6 finished, L9 and L10 timed out, L11 pending).

## Revisit when

- Kaggle's pending limit or scoring time changes enough that two finishes are no longer feasible
  before the deadline.
- The host publishes a hard wall-clock guarantee that makes a single finish predictive.
- A package finishes twice and then a third identical submit times out: reopen and require a third
  finish or a tighter budget.
