"""Counts from the 31B runs' recorded traces: compactions, how a run ended, and when it edited and submitted.

These are the counts behind 31B-g's budget and the thresholds in skills/edit-fallback/scripts/step.py (private
issue 40). One row per task-run; ids, counts and seconds only, never task text or code (the traces hold the
competition's tasks).

Input: one folder per run, as `kaggle datasets download jcblearning/htlnlp-colab-official-<label> --unzip` leaves it
(each task has `tasks/<id>/result.json` and `tasks/<id>/results/traces/trace_<id>.json`). The counts handed over on
November 19, 2026 used the labels devset-c31be8-c1 to c4 (31B-e8: 36 calls, 8 minutes) and devset-m31be-c1 to c4
(31B-e: 36 calls, 5 minutes).

    python analysis/trace_counts_31b.py --run c31be8 devset-c31be8-c1 devset-c31be8-c2 devset-c31be8-c3 devset-c31be8-c4 \\
        --run m31be devset-m31be-c1 devset-m31be-c2 devset-m31be-c3 devset-m31be-c4 \\
        --out analysis/trace_counts_31b.csv --summary analysis/trace_counts_31b.md

How each column is counted:
  compaction_count           model calls whose prompt_tokens fell below 75% of the previous call's (the evaluator
                             replaced older turns with a summary; HARNESS_README.md 7.2)
  first_compaction_call_num  the number of the model call at which that first happened
  compaction_step_seconds    seconds between such a call's step and the step before it, summed over the run
  end_code                   calls_used_up (tool_call_count >= max_tool_calls), else time_used_up (agent_seconds within
                             10 s of the limit), else ended_itself
  first_edit_seconds, last_edit_seconds   elapsed_s of the first and last step that called edit_file, ran
                             /tmp/h/edit.py, or called write_file on a path not under /tmp
  submit_seconds             elapsed_s of the first submit_patch
  is_resolved                result.json's verification.is_resolved (the run's own verifier; on the development set
                             only 74 of 129 tasks pass with the reference patch, see docs/findings.md)
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import statistics
from collections import Counter
from pathlib import Path

COLUMNS = ["run_name", "instance_id", "is_resolved", "is_patch_empty", "end_code", "tool_call_count",
           "max_tool_calls", "llm_call_count", "agent_seconds", "max_time_seconds", "compaction_count",
           "first_compaction_call_num", "compaction_step_seconds", "first_edit_seconds", "last_edit_seconds",
           "submit_seconds", "prompt_token_count", "completion_token_count"]


def _is_edit(name: str, args: str) -> bool:
    return (name == "edit_file" or (name == "run_command" and "edit.py" in args)
            or (name == "write_file" and "/tmp" not in args))


def task_row(run_name: str, result_path: Path) -> dict | None:
    result = json.loads(result_path.read_text())
    traces = glob.glob(str(result_path.parent / "results" / "traces" / "trace_*.json"))
    if "instance_id" not in result or not traces:
        return None
    budgets = result.get("budgets") or {}
    prev_tokens = prev_elapsed = None
    calls = compactions = 0
    first_compaction = first_edit = last_edit = submit = None
    compaction_seconds = 0.0
    prompt_tokens = completion_tokens = 0
    for step in json.loads(Path(traces[0]).read_text())["steps"]:
        if step.get("source") != "agent":
            continue
        elapsed = (step.get("extra") or {}).get("elapsed_s")
        metrics = step.get("metrics") or {}
        tokens = metrics.get("prompt_tokens")
        if tokens:
            calls += 1
            prompt_tokens += tokens
            completion_tokens += metrics.get("completion_tokens") or 0
            if prev_tokens and tokens < 0.75 * prev_tokens:
                compactions += 1
                first_compaction = first_compaction or calls
                if elapsed is not None and prev_elapsed is not None:
                    compaction_seconds += elapsed - prev_elapsed
            prev_tokens = tokens
        for call in step.get("tool_calls") or []:
            name, args = call.get("function_name"), json.dumps(call.get("arguments") or {})
            if _is_edit(name, args):
                first_edit = elapsed if first_edit is None else first_edit
                last_edit = elapsed
            if name == "submit_patch" and submit is None:
                submit = elapsed
        if elapsed is not None:
            prev_elapsed = elapsed
    used, cap = int(result["tool_call_count"]), budgets.get("max_tool_calls")
    seconds, limit = float(result["agent_phase_seconds"]), 60 * float(budgets.get("max_time_minutes") or 0)
    end = ("calls_used_up" if cap and used >= cap else "time_used_up" if limit and seconds >= limit - 10
           else "ended_itself")
    rnd = lambda v: "" if v is None else round(v, 1)  # noqa: E731
    return {"run_name": run_name, "instance_id": result["instance_id"],
            "is_resolved": bool((result.get("verification") or {}).get("is_resolved")),
            "is_patch_empty": not (result.get("patch") or "").strip(), "end_code": end, "tool_call_count": used,
            "max_tool_calls": cap, "llm_call_count": calls, "agent_seconds": round(seconds, 1),
            "max_time_seconds": int(limit), "compaction_count": compactions,
            "first_compaction_call_num": first_compaction or "", "compaction_step_seconds": round(compaction_seconds, 1),
            "first_edit_seconds": rnd(first_edit), "last_edit_seconds": rnd(last_edit), "submit_seconds": rnd(submit),
            "prompt_token_count": prompt_tokens, "completion_token_count": completion_tokens}


def rows_for(run_name: str, folders: list[str]) -> list[dict]:
    out = []
    for folder in folders:
        for path in sorted(Path(folder).rglob("tasks/*/result.json")):
            row = task_row(run_name, path)
            if row:
                out.append(row)
    return out


def _pct(values: list[float], q: float) -> float:
    values = sorted(values)
    return round(values[min(len(values) - 1, int(q * len(values)))], 0) if values else float("nan")


def summary(rows: list[dict]) -> str:
    """The tables quoted in issue 40 and in step.py's comments, as markdown."""
    out = ["# 31B trace counts", "", "Written by `analysis/trace_counts_31b.py`; one section per run.", ""]
    for run in sorted({r["run_name"] for r in rows}):
        mine = [r for r in rows if r["run_name"] == run]
        solved = [r for r in mine if r["is_resolved"]]
        out += [f"## {run}: {len(mine)} task-runs, {len(solved)} solved, "
                f"{sum(r['is_patch_empty'] for r in mine)} with no patch", ""]
        out += ["| How the run ended | Runs | Solved | No patch | Median seconds |", "|---|---|---|---|---|"]
        for end in ("calls_used_up", "time_used_up", "ended_itself"):
            part = [r for r in mine if r["end_code"] == end]
            median = round(statistics.median(r["agent_seconds"] for r in part)) if part else ""
            out.append(f"| {end} | {len(part)} | {sum(r['is_resolved'] for r in part)} | "
                       f"{sum(r['is_patch_empty'] for r in part)} | {median} |")
        out += ["", "| Compactions in the run | Runs | Solved |", "|---|---|---|"]
        buckets = Counter(), Counter()
        for r in mine:
            key = "3 or more" if r["compaction_count"] >= 3 else str(r["compaction_count"])
            buckets[0][key] += 1
            buckets[1][key] += r["is_resolved"]
        for key in ("0", "1", "2", "3 or more"):
            out.append(f"| {key} | {buckets[0][key]} | {buckets[1][key]} |")
        firsts = [r["first_compaction_call_num"] for r in mine if r["first_compaction_call_num"] != ""]
        share = [r["compaction_step_seconds"] / r["agent_seconds"] for r in mine if r["agent_seconds"]]
        out += ["", f"First compaction at model call (median): {statistics.median(firsts) if firsts else 'none'}. "
                f"Mean share of a run's seconds in steps with a compaction: {round(100 * statistics.mean(share), 1)}%.",
                ""]
        out += ["| Solved runs, seconds | 50th | 75th | 90th |", "|---|---|---|---|"]
        for label, column in (("first edit", "first_edit_seconds"), ("last edit", "last_edit_seconds"),
                              ("submit", "submit_seconds"), ("end", "agent_seconds")):
            values = [float(r[column]) for r in solved if r[column] != ""]
            out.append(f"| {label} | {_pct(values, .5)} | {_pct(values, .75)} | {_pct(values, .9)} |")
        late = sum(1 for r in solved if r["agent_seconds"] > 300), sum(1 for r in solved if r["agent_seconds"] > 360)
        after = sum(1 for r in solved if r["last_edit_seconds"] != "" and float(r["last_edit_seconds"]) > 285)
        out += ["", f"Solved runs that ended after 300 s: {late[0]}; after 360 s: {late[1]}. "
                f"Solved runs whose last edit came after 285 s: {after}.", ""]
        out += ["| Warning replayed | Fires on solved | Fires on failed |", "|---|---|---|"]
        failed = [r for r in mine if not r["is_resolved"]]
        for label, limit in (("no edit by 125 s", 125), ("no edit by 160 s", 160)):
            fires = lambda r: (r["agent_seconds"] > limit  # noqa: E731
                               and (r["first_edit_seconds"] == "" or float(r["first_edit_seconds"]) > limit))
            out.append(f"| {label} | {sum(map(fires, solved))} of {len(solved)} | "
                       f"{sum(map(fires, failed))} of {len(failed)} |")
        out.append("")
    runs = sorted({r["run_name"] for r in rows})
    if len(runs) == 2:
        a = {r["instance_id"] for r in rows if r["run_name"] == runs[0] and r["is_resolved"]}
        b = {r["instance_id"] for r in rows if r["run_name"] == runs[1] and r["is_resolved"]}
        out += [f"## {runs[0]} against {runs[1]}", "",
                f"Solved by both: {len(a & b)}. Only {runs[0]}: {len(a - b)} ({', '.join(sorted(a - b))}). "
                f"Only {runs[1]}: {len(b - a)} ({', '.join(sorted(b - a))}). Either: {len(a | b)}.", ""]
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--run", nargs="+", action="append", required=True, metavar=("NAME", "FOLDER"),
                        help="a run's name, then its downloaded folders")
    parser.add_argument("--out", required=True, help="the csv, one row per task-run")
    parser.add_argument("--summary", help="a markdown file with the summary tables")
    args = parser.parse_args(argv)
    rows = [row for name, *folders in args.run for row in rows_for(name, folders)]
    rows.sort(key=lambda r: (r["run_name"], r["instance_id"]))
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    text = summary(rows)
    if args.summary:
        Path(args.summary).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
