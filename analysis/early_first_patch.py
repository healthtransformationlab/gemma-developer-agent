"""When the first edit comes, on the 294 recorded 31B-e8 runs (#128).

CPU estimate from recorded runs, not a run of the change. One row per run: the call number and seconds from the
run's start of the first ``edit_file`` (tried, whether or not it applied), how the run ended, whether it produced a
patch, and whether it was solved. A call number is the 1-based position among the run's tool spans in time order,
leaving out ``run_skill_script`` (the helper install every run starts with, which the harness does not count against
the call cap). The 31B-e8 budget is 36 calls and 8 minutes, so half the budget is 240 seconds.

Inputs are two warehouse exports (warehouse ``20e58799ac61f0da``, catalog ``health_transformation_lab``, schema
``ops_agent_trace``), one JSON object per line, from the SQL in ``RUNS_SQL`` and ``TOOLS_SQL``:

    python analysis/early_first_patch.py runs.jsonl tools.jsonl analysis/early_first_patch.csv
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

LABELS = "m.tags['run_label'] rlike '^devset-(c31be8fix|c31be8)-c[1-4]$' or m.tags['run_label'] = 'k-c31be8-hard36'"
RUNS_SQL = f"""
select m.trace_id, m.tags['run_label'] as run_label, m.tags['instance_id'] as instance_id,
       m.tags['is_resolved'] as is_resolved, m.tags['ended_code'] as ended_code, m.tags['repo_name'] as repo_name,
       s.start_time_unix_nano as root_start_ns, s.end_time_unix_nano as root_end_ns,
       to_json(s.attributes:['tool_call_count']) as tool_call_count,
       to_json(s.attributes:['mlflow.spanOutputs']) as outputs
from health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata m
inner join health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
  on s.trace_id = m.trace_id and s.name = m.tags['instance_id']
where {LABELS}
"""
TOOLS_SQL = f"""
select s.trace_id, s.name, s.start_time_unix_nano as st, s.end_time_unix_nano as et, s.status.code as status_code,
       to_json(s.attributes:['step_num']) as step_num,
       case when s.name in ('edit_file', 'write_file')
            then get_json_object(to_json(s.attributes:['mlflow.spanInputs']), '$.filepath') end as filepath,
       case when s.name in ('edit_file', 'write_file', 'submit_patch')
            then substr(to_json(s.attributes:['mlflow.spanOutputs']), 1, 300) end as outputs_head
from health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
inner join health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata m on m.trace_id = s.trace_id
where ({LABELS}) and s.name <> 'model turn' and s.name <> m.tags['instance_id']
order by s.trace_id, s.start_time_unix_nano
"""

NOT_COUNTED = {"run_skill_script"}
BUDGET_SECONDS = 480  # 31B-e8: 8 minutes
EARLY_CALL = 10
COLUMNS = [
    "run_label", "instance_id", "repo_name", "is_solved", "ended_code", "call_count", "first_edit_call_num",
    "first_edit_seconds", "run_seconds", "first_edit_bucket_code", "is_edit_by_call_10", "is_edit_by_half_budget",
    "is_edit_by_half_run", "ok_edit_count", "submit_count", "is_patch_produced", "is_edits_without_submit",
]
BUCKETS = ("1-10", "11-20", "21+", "never")


def _calls(tool_spans: list[dict]) -> list[dict]:
    spans = sorted(tool_spans, key=lambda s: int(s["st"]))
    return [s for s in spans if s["name"] not in NOT_COUNTED]


def first_edit(tool_spans: list[dict], root_start_ns) -> tuple[int | None, float | None]:
    """Call number and seconds from the run's start of the first edit_file the run tried."""
    for number, span in enumerate(_calls(tool_spans), 1):
        if span["name"] == "edit_file":
            return number, (int(span["st"]) - int(root_start_ns)) / 1e9
    return None, None


def edit_bucket(call_num: int | None) -> str:
    if call_num is None:
        return "never"
    if call_num <= 10:
        return "1-10"
    if call_num <= 20:
        return "11-20"
    return "21+"


def _flag(value: bool) -> str:
    return "true" if value else "false"


def run_row(run: dict, tool_spans: list[dict]) -> dict:
    outputs = json.loads(run.get("outputs") or "{}")
    start, end = int(run["root_start_ns"]), int(run["root_end_ns"])
    run_seconds = (end - start) / 1e9
    call_num, seconds = first_edit(tool_spans, start)
    ok_edits = sum(1 for s in tool_spans if s["name"] == "edit_file" and s.get("status_code") == "STATUS_CODE_OK")
    submits = sum(1 for s in tool_spans if s["name"] == "submit_patch")
    return {
        "run_label": run["run_label"],
        "instance_id": run["instance_id"],
        "repo_name": run.get("repo_name") or run["instance_id"].rsplit("_", 1)[0],
        "is_solved": _flag(run.get("is_resolved") == "true"),
        "ended_code": run.get("ended_code") or outputs.get("ended_code", ""),
        "call_count": len(_calls(tool_spans)),
        "first_edit_call_num": "" if call_num is None else call_num,
        "first_edit_seconds": "" if seconds is None else round(seconds, 1),
        "run_seconds": round(run_seconds, 1),
        "first_edit_bucket_code": edit_bucket(call_num),
        "is_edit_by_call_10": _flag(call_num is not None and call_num <= EARLY_CALL),
        "is_edit_by_half_budget": _flag(seconds is not None and seconds <= BUDGET_SECONDS / 2),
        "is_edit_by_half_run": _flag(seconds is not None and seconds <= run_seconds / 2),
        "ok_edit_count": ok_edits,
        "submit_count": submits,
        "is_patch_produced": _flag(bool((outputs.get("patch") or "").strip())),
        "is_edits_without_submit": _flag(ok_edits > 0 and submits == 0),
    }


def summarize(rows: list[dict]) -> dict:
    """Capped runs with no early edit, solves by first-edit bucket, and edits never submitted."""
    out: dict = {}
    for code in ("time_cap", "call_cap"):
        capped = [r for r in rows if r["ended_code"] == code]
        out[code] = {
            "runs": len(capped),
            "no_edit_by_call_10": sum(1 for r in capped if r["is_edit_by_call_10"] != "true"),
            "no_edit_by_half_budget": sum(1 for r in capped if r["is_edit_by_half_budget"] != "true"),
        }
    out["buckets"] = {}
    for bucket in BUCKETS:
        group = [r for r in rows if r["first_edit_bucket_code"] == bucket]
        out["buckets"][bucket] = {"runs": len(group), "solved": sum(1 for r in group if r["is_solved"] == "true")}
    unsent = [r for r in rows if r["is_edits_without_submit"] == "true"]
    out["edits_without_submit"] = len(unsent)
    out["edits_without_submit_by_end"] = dict(Counter(r["ended_code"] for r in unsent))
    out["edits_without_submit_with_patch"] = sum(1 for r in unsent if r.get("is_patch_produced") == "true")
    solved = [r for r in rows if r["is_solved"] == "true"]
    out["solved"] = len(solved)
    out["solved_after_call_10"] = sum(1 for r in solved if r["is_edit_by_call_10"] != "true")
    out["solved_after_half_budget"] = sum(1 for r in solved if r["is_edit_by_half_budget"] != "true")
    return out


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def build(runs_path: Path, tools_path: Path) -> list[dict]:
    spans = defaultdict(list)
    for span in _jsonl(tools_path):
        spans[span["trace_id"]].append(span)
    rows = [run_row(run, spans[run["trace_id"]]) for run in _jsonl(runs_path)]
    return sorted(rows, key=lambda r: (r["run_label"], r["instance_id"]))


def _pct(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "0/0"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    runs_path, tools_path, out_path = map(Path, args)
    rows = build(runs_path, tools_path)
    with out_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    s = summarize(rows)
    print(f"{len(rows)} runs -> {out_path}")
    for code in ("time_cap", "call_cap"):
        c = s[code]
        print(f"{code}: no edit by call 10 {_pct(c['no_edit_by_call_10'], c['runs'])}; "
              f"no edit by 240 s {_pct(c['no_edit_by_half_budget'], c['runs'])}")
    for bucket, c in s["buckets"].items():
        print(f"first edit {bucket}: solved {_pct(c['solved'], c['runs'])}")
    print(f"successful edit but no submit_patch: {s['edits_without_submit']} {s['edits_without_submit_by_end']}, "
          f"{s['edits_without_submit_with_patch']} with a patch recorded")
    print(f"solved runs whose first edit came after call 10: {s['solved_after_call_10']} of {s['solved']}; "
          f"after 240 s: {s['solved_after_half_budget']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
