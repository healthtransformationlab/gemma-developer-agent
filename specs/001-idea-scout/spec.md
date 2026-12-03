# 001: ResearchForge finds, packages and tests outside ideas every day

Asked by the owner on 2026-11-26: "Lets get ideas run test we should have been doing this update our research forge to
do this going forward", for both models ("we want those ideas for both models").

## Why

ResearchForge (the idea pool in `analysis/research_ledger.py` and `ideas_view.py`, the directions in
`analysis/steering.csv`, the daily brief, the approvals panel) keeps and steers our own ideas. Nothing in it looks
outward. The two files of outside reads, `analysis/public_notebook_ideas.csv` and `analysis/e4b_public_notebooks.csv`,
are filled by hand, sometimes days after a notebook appears. The leaderboards' lines are read by hand and not kept as a
series.

On 2026-11-26 our three vote ideas failed their marks (finding 28). Every E4B setup we have run solves the same 4 of
the 23 practice tasks. The one way left to raise the expected score this week is a better published config, and no
part of ResearchForge would notice one. AGENTS.md already asks to look outward first ("Below the top 10%"); this spec
makes it a step that runs every day.

## User stories

### US1: scout both leaderboards and new public notebooks every day (P1) #179

Each day, one command reads both leaderboards (the host's small-model board and the main board) and keeps their lines
as a series. It also reads every public notebook of the competition run since the last scan, for both models, and
records each version's model, budgets, thinking budget, temperature, prompt hash, any claimed public score and licence.
It flags a new config and a claim above our best (E4B or E2B above 0.08, 31B above 0.17).

### US2: a scouted config becomes a tested package in one command (P1) #180

A flagged notebook's submission files are written to `agents/public/<slug>/package/`, with a deterministic build and
its source recorded. They are then checked on CPU by the competition's own compiler, for allowed files and for a
byte-identical build. The live test of a public config is a leaderboard draw, which only the owner approves; the
command prints that proposal and submits nothing.

### US3: leads reach ResearchForge's steering and the daily brief (P2) #181

A lead above our best, or a new config whose package compiles, becomes a direction in `analysis/steering.csv` and a
row in `analysis/public_notebook_ideas.csv`. The daily brief gains a scout line: both boards' tops and lines against
the previous reading, and the new leads. The owner's daily scheduled task runs the scout and reports only changes.

## Out of scope

- Reading the Kaggle discussion forum automatically. It has no API in the Kaggle CLI, so forum reads stay a research
  task; their leads are added by hand to the same files.
- Submitting, or starting a GPU run, from any of this.
- Judging an idea by another team's score. A claim is a lead, and a slot is the test (AGENTS.md).

## Success

- The daily scheduled task runs `scan` and `promote` unattended and reports a new public config claiming more than our
  best on the day it appears.
- A flagged notebook can be a compiled, byte-identical package in one command.
- `leaderboard_line.csv` holds one reading per board per day until the deadline (2026-12-02).
