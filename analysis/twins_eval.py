"""Would analysis/twins.py have pointed at the twin a failed run missed? (#128)

CPU estimate from recorded runs, not a run of the change. For each recorded 31B practice run
(``devset-c31be8-c1..c4``, ``devset-c31be8fix-c1..c4``) at its task's base commit:

- the agent's changed functions come from the run's final patch (the root span's outputs), or, for a run with no
  patch, from replaying its successful ``edit_file`` calls on the base files;
- the reference's changed functions come from the task's reference patch, the same way;
- ``twins.list_twins`` lists the unchanged twins of the agent's functions.

A hit is a failed run where a listed twin is one the reference changed. A false alarm is a run where the checker lists
a twin the reference did not change. The pass mark (ADR 0004, fixed in #128 before the run): at least 8 hits, and false
alarms on at most a quarter of the solved runs where the checker fires. Reference patches are read here to measure
only; nothing that reads them is shipped. hard36 runs are our own repositories and have no entry in tasks.jsonl, and
httpx_3672's base commit is not in the clone; both are skipped.

    python analysis/twins_eval.py runs.jsonl tools.jsonl spans.jsonl tasks.jsonl LIBS_DIR analysis/twins_eval.csv

``runs.jsonl`` and ``tools.jsonl`` come from the SQL in ``analysis/early_first_patch.py``; ``spans.jsonl`` holds the
``edit_file`` inputs (``mlflow.spanInputs``) of the same runs; ``LIBS_DIR`` holds full clones of fastapi, rich,
requests and httpx.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("twins", HERE / "twins.py")
twins = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("twins", twins)
_spec.loader.exec_module(twins)

MIN_HITS = 8
MAX_FALSE_ALARM_SHARE = 0.25
COLUMNS = [
    "run_label", "instance_id", "repo_name", "is_solved", "agent_source_code", "agent_function_count",
    "reference_function_count", "twin_count", "is_fired", "missed_twin_count", "is_missed_twin", "false_alarm_count",
    "is_false_alarm", "missed_twin_text", "twins_text",
]
REPOS = ("fastapi", "rich", "requests", "httpx")


def _key(item) -> tuple[str, str]:
    if isinstance(item, tuple):
        return item
    return (item.file, item.qualname)


def score_run(agent, listed, reference, *, is_solved: bool) -> dict:
    """Hit and false-alarm flags for one run, from sets of (file, qualname)."""
    agent = {_key(x) for x in agent}
    shown = {_key(x) for x in listed} - agent
    reference = {_key(x) for x in reference}
    missed = shown & reference
    alarms = shown - reference
    return {
        "is_fired": bool(shown),
        "missed_twin_count": len(missed),
        "is_missed_twin": (not is_solved) and bool(missed),
        "false_alarm_count": len(alarms),
        "is_false_alarm": bool(alarms),
        "missed": sorted(missed),
    }


def passes(*, hit_count: int, fired_count: int, false_alarm_count: int) -> bool:
    return hit_count >= MIN_HITS and false_alarm_count <= MAX_FALSE_ALARM_SHARE * fired_count


def edit_functions(root: Path, edits: list[dict]) -> set[tuple[str, str]]:
    """Functions the run's successful edit_file calls touched, replayed in order on the base files."""
    root = Path(root)
    current: dict[str, str] = {}
    found: set[tuple[str, str]] = set()
    for edit in edits:
        rel = twins.norm_path(edit.get("filepath"))
        old = edit.get("old_string") or ""
        if not edit.get("ok") or not old or not twins.is_library_file(rel):
            continue
        if rel not in current:
            path = root / rel
            if not path.is_file():
                continue
            current[rel] = path.read_text(encoding="utf-8", errors="replace")
        text = current[rel]
        at = text.find(old)
        if at < 0:
            continue
        first = text.count("\n", 0, at) + 1
        last = first + old.count("\n")
        try:
            functions = twins.module_functions(text, rel)
        except (SyntaxError, ValueError):
            functions = []
        for fn in functions:
            if fn.start <= last and first <= fn.end:
                found.add((rel, fn.qualname))
        current[rel] = text[:at] + (edit.get("new_string") or "") + text[at + len(old):]
    return found


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def _edits_by_trace(spans_path: Path, tools_path: Path) -> dict[str, list[dict]]:
    status = {(t["trace_id"], str(t["st"])): t.get("status_code") for t in _jsonl(tools_path)
              if t["name"] == "edit_file"}
    edits = defaultdict(list)
    for span in sorted(_jsonl(spans_path), key=lambda s: int(s["st"])):
        if span["name"] != "edit_file":
            continue
        try:
            inputs = json.loads(span.get("inputs") or "{}")
        except json.JSONDecodeError:
            continue
        if isinstance(inputs, str):
            inputs = json.loads(inputs)
        inputs["ok"] = status.get((span["trace_id"], str(span["st"]))) == "STATUS_CODE_OK"
        edits[span["trace_id"]].append(inputs)
    return edits


def _checkout(clone: Path, commit: str, into: Path) -> bool:
    if subprocess.run(["git", "-C", str(clone), "cat-file", "-e", f"{commit}^{{commit}}"],
                      capture_output=True).returncode != 0:
        return False
    archive = subprocess.run(["git", "-C", str(clone), "archive", commit], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(into), "--wildcards", "*.py"], input=archive, check=True,
                   capture_output=True)
    return True


def _text(items) -> str:
    return ";".join(f"{f}::{q}" for f, q in sorted(items))


def build(runs_path, tools_path, spans_path, tasks_path, libs_dir) -> tuple[list[dict], list[str]]:
    tasks = {t["instance_id"]: t for t in _jsonl(tasks_path)}
    edits = _edits_by_trace(spans_path, tools_path)
    by_task = defaultdict(list)
    for run in _jsonl(runs_path):
        if run["run_label"].startswith("devset-"):
            by_task[run["instance_id"]].append(run)
    rows, skipped = [], []
    for instance_id in sorted(by_task):
        task = tasks.get(instance_id)
        repo = instance_id.rsplit("_", 1)[0]
        with tempfile.TemporaryDirectory(prefix="twins_") as tmp:
            root = Path(tmp)
            if task is None or not _checkout(Path(libs_dir) / repo, task["base_commit"], root):
                skipped.append(instance_id)
                continue
            index = twins.index_functions(root)
            reference = twins.changed_functions(root, task["patch"])
            for run in sorted(by_task[instance_id], key=lambda r: r["run_label"]):
                outputs = json.loads(run.get("outputs") or "{}")
                patch = outputs.get("patch") or ""
                if patch.strip():
                    agent, source = twins.changed_functions(root, patch), "patch"
                else:
                    agent, source = edit_functions(root, edits.get(run["trace_id"], [])), "edits"
                if not agent:
                    source = "none"
                listed = twins.list_twins(root, sorted(agent), index=index)
                solved = run.get("is_resolved") == "true"
                s = score_run(agent, listed, reference, is_solved=solved)
                rows.append({
                    "run_label": run["run_label"],
                    "instance_id": instance_id,
                    "repo_name": repo,
                    "is_solved": "true" if solved else "false",
                    "agent_source_code": source,
                    "agent_function_count": len(agent),
                    "reference_function_count": len(reference),
                    "twin_count": len(listed),
                    "is_fired": "true" if s["is_fired"] else "false",
                    "missed_twin_count": s["missed_twin_count"],
                    "is_missed_twin": "true" if s["is_missed_twin"] else "false",
                    "false_alarm_count": s["false_alarm_count"],
                    "is_false_alarm": "true" if s["is_false_alarm"] else "false",
                    "missed_twin_text": _text(s["missed"]),
                    "twins_text": ";".join(f"{t.kind_code}:{t.file}::{t.qualname}" for t in listed),
                    "_reference": reference,
                    "_agent": agent,
                })
    return rows, skipped


def summarize(rows: list[dict]) -> dict:
    """Per library and in total: runs, the checker's hits on failed runs, and its false alarms."""
    out = {}
    for repo in (*REPOS, "all"):
        g = [r for r in rows if repo == "all" or r["repo_name"] == repo]
        failed = [r for r in g if r["is_solved"] == "false"]
        solved = [r for r in g if r["is_solved"] == "true"]
        out[repo] = {
            "runs": len(g),
            "failed": len(failed),
            "failed_with_change": sum(1 for r in failed if r["agent_source_code"] != "none"),
            "failed_missed_some_reference": sum(
                1 for r in failed if r["agent_source_code"] != "none" and r["_reference"] - r["_agent"]),
            "failed_fired": sum(1 for r in failed if r["is_fired"] == "true"),
            "hits": sum(1 for r in failed if r["is_missed_twin"] == "true"),
            "solved": len(solved),
            "solved_fired": sum(1 for r in solved if r["is_fired"] == "true"),
            "solved_false_alarms": sum(1 for r in solved if r["is_false_alarm"] == "true"),
            "fired": sum(1 for r in g if r["is_fired"] == "true"),
            "false_alarms": sum(1 for r in g if r["is_false_alarm"] == "true"),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 6:
        print(__doc__, file=sys.stderr)
        return 2
    runs_path, tools_path, spans_path, tasks_path, libs_dir, out_path = map(Path, args)
    rows, skipped = build(runs_path, tools_path, spans_path, tasks_path, libs_dir)
    with out_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = summarize(rows)
    print(f"{len(rows)} runs -> {out_path}; skipped tasks: {', '.join(skipped) or 'none'}")
    for repo, c in summary.items():
        print(f"{repo:9} runs {c['runs']:3}  failed {c['failed']:3} (changed a function {c['failed_with_change']}, "
              f"missed some reference function {c['failed_missed_some_reference']}, fired {c['failed_fired']}, "
              f"hits {c['hits']})  solved {c['solved']:3} (fired {c['solved_fired']}, "
              f"false alarms {c['solved_false_alarms']})  all fired {c['fired']}, false alarms {c['false_alarms']}")
    total = summary["all"]
    ok = passes(hit_count=total["hits"], fired_count=total["solved_fired"],
                false_alarm_count=total["solved_false_alarms"])
    print(f"verdict: {'pass' if ok else 'fail'} (hits {total['hits']}, mark >= {MIN_HITS}; false alarms on "
          f"{total['solved_false_alarms']} of {total['solved_fired']} solved runs where it fires, mark <= "
          f"{MAX_FALSE_ALARM_SHARE:.0%}; all runs {total['false_alarms']} of {total['fired']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
