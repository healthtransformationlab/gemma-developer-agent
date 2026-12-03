# Private PR 39 review: every failed practice patch labelled from the verifier

Closes #38. Files: `analysis/failure_trace/*`, `docs/findings.md` (finding 14).

## Findings (verified)

- ✅ The verdicts come from `official_verify.py` and agree with the kernel on all 130 failed patches.
- ✅ Finding 14's counts match `func_runs.csv` (functions) and `trace_labels.csv` (error kinds).
- 🟡 Function labels come from diff hunk headers: a hunk outside any def counts as `<module>`, and a change deep in a long function counts as the enclosing def. That's coarse, but the same for both sides.
- 🟡 Error kinds come from regex rules on pytest output: 6 patches fall in "other". The rules are in `trace_parse.py`.
- 🔵 The scripts point at session-local paths; the README says how to rerun them.

## Verdict

Approve with nits. Analysis only; no agent change.
