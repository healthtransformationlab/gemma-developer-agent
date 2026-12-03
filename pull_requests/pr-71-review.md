# Review: ntfy control panel

## Summary

`analysis/notify.py` is the only sender (`needs_you`, `result`, `daily`).
`analysis/approvals.py` listens on `NTFY_REPLY_TOPIC`, runs one `gpu:` or
`submit:` command per Yes, and appends `analysis/approval_log.csv`.
`analysis/control_panel.py` watches leaderboard status, GPU ready/graded files,
and the ResearchForge watcher heartbeat (45 minutes → urgent alert, no buttons).
User systemd units restart themselves.

## Checks

- [x] `pytest tests/test_notify.py tests/test_approvals.py tests/test_control_panel.py`
- [x] Topics only from environment; not printed or committed
- [x] One live test of each kind sent
- [x] `gemma-approvals` and `gemma-control-panel` active with `Restart=always`
