# Review: rank the steer page from the trace tables

Closes #65. Branch `data/65-sync-learnings`.

## What was checked

- The fixture tests fail without the module and pass with it (9 sync tests, 12 ledger tests). A second pass does not grade a from-traces row or add it twice. A Colab source name is the run, not a label that only appears in the evidence. A same-machine peer is the baseline ahead of an earlier label on another machine.
- The live sync read `coding_agent_trace_metadata` and `coding_agent_trace_unified`. `run_scoreboard.csv` has 56 labels and 1492 tasks. The two Kaggle harder-set rows are `k-c31be8-hard36` (11 of 36, 253 seconds, 36 calls) and `k-c31be8-calls50-hard36` (14 of 36, 305 seconds, 50 calls). Different call budgets, so the group key marks them not comparable. The idea stays closed (`no_clear_move`).
- Failure rows are counts and ids. `patch_stripped` is 0: the traces do not record the grader removing a test file. Context wipes are 4 tasks in 3 runs. Writes refused for path traversal are 334 tasks in 27 runs.
- ResearchForge at 127.0.0.1:7842 reads this repo and shows the five directions: forced-test-before-submit, budget-aware-additions, e4b-all-stack, kept-repair-policy, short-anchors.

## Limit

The trace tags do not carry a GPU type. Labels that start with `k-` are recorded as Kaggle 4xL4. Other labels stay `unknown`, so they are not compared with each other. A Colab GPU type is not in the table.
