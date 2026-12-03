# Failure trace: every failed practice patch, labelled from the verifier

Issue 38. Built 2026-11-19 on CPU. Practice runs only (the competition's 129 public tasks); never a leaderboard result.

**Runs:** five agent versions on the 74 passable practice tasks (reference passes in the kernel, or some run solved
it). These are 31B-e8 (`devset-c31be8-c1..c4`), the public bundle (`devset-cpub-c1..c4`), the public bundle plus
`find.py --tests` (`devset-cpubtests-c1..c4`), the multi-part rule (`devset-cpubbig-48`) and 31B-e8-fix
(`devset-c31be8fix-c1,c2,c4`, partial). The results are in Kaggle datasets `jcblearning/htlnlp-colab-official-<label>`.

| File | One row per | Made by |
|---|---|---|
| `attrib_runs.csv` | run (300): task facts, behaviour from the trace, where the patch landed | `attrib.py` |
| `func_runs.csv` | run: functions the reference fix changes (hunk headers, tests left out), functions the patch touched, what the fix must add (`raise`, a new def or class, a branch, an import) | `funcs.py` |
| `trace_labels.csv` | failed patch with a diff (130 on 44 tasks): error kind, failing tests, library frames, first `E` line, joined to the function-level stage | `trace_job.py`, then `trace_parse.py` |

**Verdicts:** `health-transformation-lab-nlp/kaggle/official_verify.py --patch file` (swegemma 0.2.11
`verify_task`, subprocess sandbox), one snapshot at a time, each run capped at 8 GiB of address space. The verifier
agreed with the kernel's verdict on all 130 (0 disagreements). Five patches made the tests run out of memory under the
cap. The scorer's own sandbox caps containers at 4 GiB, so those fail there too.

The scripts read the session's local copies of the results (`/tmp/claude-0/...`). To rerun them, download the
datasets above and change the paths at the top of each script.
