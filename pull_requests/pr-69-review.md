# Review: track leaderboard entry wall hours

## Summary

Adds `analysis/leaderboard_entry.csv` and the builder that fills it from the
submission watcher's observed pending→terminal transitions (never guessed). The
run scoreboard gains `wall_hours` and `below_017_mean`. The steer snapshot and
daily brief show pending elapsed hours and the 12-hour timeout clock.

## Checks

- [x] `pytest tests/test_leaderboard_entry.py tests/test_sync_learnings.py`
- [x] Unknown finish times are the literal `unknown`
- [x] 58575084 is `Notebook Timeout`; 58486057 wall 27.00 h from watcher logs
- [x] Candidates at 253 s / 305 s mean are flagged `below_017_mean=no`
