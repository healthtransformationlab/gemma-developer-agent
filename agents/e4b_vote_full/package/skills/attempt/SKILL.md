---
name: attempt
description: Starts each fresh attempt at the issue (saving the previous attempt's change and resetting the code), and at the end applies the change most attempts agree on.
---

# attempt

- Before each attempt: `run_skill_script` with `skill_name` `attempt` and `file_path` `scripts/start.py`, and no other argument (never `args`).
- At the end: `run_skill_script` with `skill_name` `attempt` and `file_path` `scripts/vote.py`, and no other argument (never `args`).
