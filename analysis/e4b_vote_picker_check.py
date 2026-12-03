"""CPU check for a test-aware pick among full E4B attempts (#172). Free: reads recorded runs only.

For every 3-run subset of the given full E4B runs, each task gets:
  single  - each member's own verdict (mean over the three);
  vote    - E4B-vote's choose() over the three patches (largest agreeing group, ties to the smallest change);
  picker  - among the patches whose run's LAST test command passed (pytest/unittest output with passes and no
            failures or errors), choose(); when none passed, the vote;
  oracle  - any of the three solved it.
Stop rule, set before running: the picker must beat the single-run mean by at least 1.0 task of 23.

usage: python -I analysis/e4b_vote_picker_check.py agents/e4b_vote/package/skills/attempt/scripts/attempt.py RUN_DIR [RUN_DIR ...]
Run on 2026-11-26 over devset-e4b-all-k, -colab-l4, -max-output-8192, -nothink, -prompt98-out8192 and -tests (each
<run>/working/tasks/<id>/result.json and results/traces/): single 4.00, vote 5.10, picker 5.35, oracle 5.90 of 23.
"""
import importlib.util
import itertools
import json
import re
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("attempt", sys.argv[1])
attempt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(attempt)

TEST_CMD = re.compile(r"\b(pytest|unittest)\b")
PASSED = re.compile(r"\b\d+ passed\b|\bOK\b(?! \(skipped)")
FAILED = re.compile(r"\b\d+ (failed|errors?)\b|\bFAILED\b|\bERROR\b|Traceback")


def last_test_status(trace_path):
    """'pass', 'fail' or 'none' for the run's last test command."""
    steps = json.loads(Path(trace_path).read_text()).get("steps", [])
    status, pending = "none", {}
    for s in steps:
        for c in s.get("tool_calls") or []:
            cmd = json.dumps(c.get("arguments") or {})
            if (c.get("function_name") == "run_command") and TEST_CMD.search(cmd):
                pending[c.get("tool_call_id")] = True
        obs = s.get("observation") or {}
        content = obs.get("content")
        if content is None:
            continue
        text = content if isinstance(content, str) else json.dumps(content)
        # observations follow their calls; take the latest observation that looks like a test run's output
        if pending and (PASSED.search(text) or FAILED.search(text) or "collected" in text or "no tests ran" in text):
            status = "fail" if FAILED.search(text) or "no tests ran" in text else ("pass" if PASSED.search(text) else "fail")
            pending = {}
    return status


def load(run_dir):
    out = {}
    for res in Path(run_dir).glob("working/tasks/*/result.json"):
        d = json.loads(res.read_text())
        if "instance_id" not in d:
            continue
        traces = list(res.parent.glob("results/traces/*.json"))
        out[d["instance_id"]] = (d.get("patch") or "", bool((d.get("verification") or {}).get("is_resolved")),
                                 last_test_status(traces[0]) if traces else "none")
    return out


runs = {Path(r).name: load(r) for r in sys.argv[2:]}
labels = sorted(runs)
shared = sorted(set.intersection(*(set(v) for v in runs.values())))
print("runs", len(labels), "shared tasks", len(shared))
for l in labels:
    st = [runs[l][t][2] for t in shared]
    print(f"  {l}: solved {sum(runs[l][t][1] for t in shared)}; last test pass {st.count('pass')} fail {st.count('fail')} "
          f"none {st.count('none')}; solved|pass {sum(runs[l][t][1] for t in shared if runs[l][t][2] == 'pass')}"
          f" solved|not-pass {sum(runs[l][t][1] for t in shared if runs[l][t][2] != 'pass')}")
tot = {"single": 0.0, "vote": 0, "picker": 0, "oracle": 0}
subsets = list(itertools.combinations(labels, 3))
for sub in subsets:
    for t in shared:
        rows = [runs[l][t] for l in sub]
        tot["single"] += sum(r[1] for r in rows) / 3
        v = attempt.choose([r[0] for r in rows])
        tot["vote"] += v is not None and rows[v][1]
        passing = [i for i, r in enumerate(rows) if r[2] == "pass"]
        if passing:
            p = attempt.choose([rows[i][0] for i in passing])
            pick = passing[p] if p is not None else v
        else:
            pick = v
        tot["picker"] += pick is not None and rows[pick][1]
        tot["oracle"] += any(r[1] for r in rows)
n = len(subsets)
print(f"{n} subsets; mean solved of {len(shared)}: " + ", ".join(f"{k} {v / n:.2f}" for k, v in tot.items()))
