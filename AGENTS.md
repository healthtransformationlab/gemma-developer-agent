# AGENTS.md

The shared rules are in `.conventions/AGENTS-common.md` (vendored from pipeline-doctor; version in
`.conventions/VERSION`). This file adds what is specific to this repository: a competition entry and its paper.

## Ground rules for this repo

- **No number is a result until a run produced it.** The evaluator writes `results/<run>/summary.json`;
  a figure in `paper/` or `README.md` names the run it came from, with its interval. A dry run or a sample
  of two tasks is labelled as such.
- **The competition's rules win.** `docs/rulebook-notes.md` and `docs/dataset-format.md` summarise them;
  the dataset's `HARNESS_README.md` is authoritative where they differ. One base model across all agents;
  declarative YAML only; allowed file extensions only; no symlinks; under 3 GiB.
- **The grader strips test files and runner config** from every patch, so the agent fixes library code.
- **Task text is never written after the fact.** The DataOps task set's problem statements are the source
  repo's own issues, PR descriptions and commit messages, with a fidelity tier.
- **Secrets**: the Kaggle token lives in the Kaggle account and a GitHub environment secret, never here.

## Kaggle GPU hours

Development-set runs of this repository's PRs use the same Kaggle account, and so the same weekly GPU hours, as
health-transformation-lab-nlp, whose AGENTS.md ("Failures, retries and reruns") holds the full rules (#110). On
November 15 the week's hours were spent a day in.

- **Read the quota before and after every run**: `python kaggle/gpu_quota.py` in health-transformation-lab-nlp
  (used, allowed, left, refresh; it refreshes Saturday 00:00 UTC). Put the run's cost in its record.
- **One GPU run at a time**, across every session on the account. Say so to the other sessions before starting one.
- **A PR's effect on the score is measured by a leaderboard entry**, which runs on the host's machines; a
  development-set run of 23 tasks is for a mechanism (failed edits, context-window endings), not a resolve rate.
- **Keep a reserve** of about 10 hours until the last two days before the refresh.
- **Every GPU run goes to the owner's Colab by default**, so the Kaggle pool isn't spent. A Kaggle GPU run is an
  exception, for what only the competition's hardware or image decides.
  **Weekly threshold** (health-transformation-lab-nlp ADR 0011, amends 0007): while hours left are **above** the
  reserve floor (~10 hours until the last two days before Saturday 00:00 UTC; then 0), a Kaggle GPU run may start
  without a fresh yes (agent, overnight, or autorun), still one at a time after reading the quota. **At or below the
  floor**, each Kaggle GPU run needs the owner's explicit yes in the session that starts it; "do what you
  recommend" does not spend the reserve. Submissions always need yes.
- **Recorded traces and CPU come first** (a kernel's traces download for free; the competition's graphs and embeddings
  run on CPU), and a development-set run is never started to compare resolve counts: six of them on the same 23 tasks
  resolved 3 or 4 each (p = 1.0).
- **One change per leaderboard entry**, booked in a shared plan, except the two final candidates, which stack their
  changes (ADR 0002, #152).

The decisions and their reasons: health-transformation-lab-nlp ADR 0007 (#120) and ADR 0011 (#886).

## Below the top 10%: new ideas first

While our best scored entry is below the public leaderboard's top-10% score, a session's work is a significantly new
idea: finding one, sizing it, building it. Reading logs and tuning what is already there wait. The owner asked for
this on November 18, 2026 ("aggressively look for significantly new ideas if we are not in the top 10% of the
leaderboard"). The rule ends when an entry of ours scores at or above the line (#42).

- **Read the line first.** Before choosing work, take the top-10% score from a dated download of the public
  leaderboard and write it beside our best score in `docs/leaderboard-plan.md`. On November 19, 2026, 5:16 AM UTC
  (11:16 PM Central on November 18) the line was still 0.20 (692 of 6,107 teams at 0.20 or above; top 10% is rank
  611); our best is 0.17 (31B-e8, ref 58486057; team `jcblearning` at rank 2,966 of 6,107 on that download). The
  prior reading was November 16 (635 of 5,896 at 0.20 or above).
- **New means a different mechanism, aimed at three tasks or more.** An idea is new when it changes what the agent
  does during a task and targets a failure worth at least three of the public score's about 58 tasks (the three-task
  rule, #142). A reworded prompt sentence, a budget number, a threshold, or another reading of runs already recorded
  is a tweak.
- **Look outward first.** Entries and write-ups that score above the line (public notebooks, the forum, the papers
  they cite), then the failure groups in `docs/findings.md`. Each idea gets a row in `analysis/ideas.csv` before work
  starts on it: what it changes, the failure it targets, and the result that would stop it.
- **Trace reading serves a named idea.** A CPU check on recorded traces sizes an idea or kills it, and its question
  and its stop are written before it starts. Reading that names no idea, or that explains a run a second time, waits.
- **Tweaks take no leaderboard slot and no GPU run of their own.** They are held, and go in only inside a stacked
  candidate (ADR 0002).
- **Unchanged:** an idea is judged on our own runs, and another team's score is a lead, not a verdict; a GPU run
  needs the owner's explicit yes; the competition's rules win.
- **Say where the time went.** A status to the owner gives our score, the line and the new idea in hand. A session
  that went to tweaks or logs says so, and why.

## Pull requests, reviews and merge

Copied from health-transformation-lab-nlp (standing merge rule there is #497). Every pull request gets a
review written to `pull_requests/pr-private-<n>-review.md` against `.claude/review-rubric.md`, via
`/create-pr` or `/pr-review` (see `CLAUDE.md`). Use the `pr-private-` prefix so archived public-repo
`pr-<n>-review.md` files in this folder are not overwritten (`pull_requests/README.md`).

**CI enforces the file (#120).** Workflow `PR review file` (`.github/workflows/pr-review-file.yml`) fails
unless that path exists on the PR head and its frontmatter `verdict` is `approve` or `approve-with-nits`.
`dependabot/`, `renovate/` and `kaggle-results/` are exempt. A `request-changes` verdict stays red until
the findings are fixed and the review is rewritten.

**An agent merges its own PR when it's ready, without waiting to be told.** Ready means every check is
green on the latest commit, there's no merge conflict, and its `pull_requests/pr-private-<n>-review.md`
finds nothing blocking. These still wait for the owner to say "merge":

- a PR that starts a run on limited compute (Kaggle GPU, a paid endpoint, or a shared Colab session that
  would spend the competition pool): nothing is billed from merge alone, but starting the run needs the
  owner's explicit yes in that session (see "Kaggle GPU hours");
- one that publishes outside this repo (Kaggle, Hugging Face, the website) or opens a leaderboard entry;
- one that deletes data, tables or branches, or changes these rules;
- one the owner has said to hold.

Before merging, check open PRs and recent commits on `main` for the same work. If another session already
did it, close yours, saying so.

## Layout

`agent.yaml`, `prompts/`, `sub_agents/`, `configs/`, `eval_config.yaml`, `skills/` are the submission;
`tasks/` is the DataOps task set; `paper/` the writeup; `docs/` what the rules and the starter notebook say.
