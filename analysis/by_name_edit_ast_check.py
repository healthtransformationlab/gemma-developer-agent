"""CPU estimate: by-name function replace + ast.parse restore (#94).

For each edit_file on the named 31B-e8 Unity Catalog runs, record whether it failed and why,
whether it sits inside one function (and that function's length), whether a successful edit
left a file that fails ast.parse (from the next run_command or an in-memory replay on the
last read_file of that path), and whether a by-name replace or an ast check would have helped.

Every number is a CPU estimate from recorded runs, not a run of the change.

    python analysis/by_name_edit_ast_check.py --out analysis/by_name_edit_ast_check.csv

Needs DATABRICKS_HOST, DATABRICKS_TOKEN; warehouse default 20e58799ac61f0da.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import os
import re
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

LABELS = (
    "devset-c31be8fix-c1", "devset-c31be8fix-c2", "devset-c31be8fix-c3", "devset-c31be8fix-c4",
    "devset-c31be8-c1", "devset-c31be8-c2", "devset-c31be8-c3", "devset-c31be8-c4",
    "k-c31be8-hard36",
)
DEFAULT_WAREHOUSE = "20e58799ac61f0da"
RETYPE_LINES = 80
SYNTAX_RE = re.compile(r"syntaxerror|invalid syntax|py_compile|ast\.parse", re.I)

COLUMNS = [
    "run_label", "run_family_code", "instance_id", "is_resolved", "call_num", "filepath",
    "failure_kind_code", "is_single_function", "function_name", "function_line_count",
    "is_retype_risk", "is_by_name_avoidable",
    "is_syntax_break", "syntax_break_source_code", "is_ast_check_catchable",
]


def run_family_code(run_label: str) -> str:
    if "c31be8fix" in run_label:
        return "scratch_fix"
    if run_label.startswith("k-") or "hard36" in run_label:
        return "hard36"
    return "c31be8"


def failure_kind(error_text: str | None, status_code: str | None = None) -> str:
    text = (error_text or "").lower()
    if "occurs" in text and "times" in text:
        return "ambiguous"
    if "not found" in text:
        return "not_found"
    if text.strip():
        return "other"
    code = (status_code or "").upper()
    if "ERROR" in code:
        return "other"
    return "ok"


def ast_ok(source: str | None) -> bool:
    if source is None:
        return False
    try:
        ast.parse(source)
        return True
    except SyntaxError:
        return False


def apply_replacement(file_text: str, old: str, new: str) -> str | None:
    if old is None or new is None:
        return None
    if file_text.count(old) != 1:
        return None
    return file_text.replace(old, new, 1)


def syntax_break_from_command(text: str | None) -> bool:
    return bool(text and SYNTAX_RE.search(text))


def _defs(tree: ast.AST) -> list[ast.AST]:
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append(node)
    return out


def _wrapped_module(snippet: str) -> str:
    """Try parsing a snippet; if it looks like an indented body, wrap in a dummy def."""
    try:
        ast.parse(snippet)
        return snippet
    except SyntaxError:
        pass
    indented = "\n".join("    " + ln if ln.strip() else ln for ln in snippet.splitlines())
    return f"def __wrap__():\n{indented}\n"


def function_span_info(old_string: str | None, file_text: str | None) -> dict:
    """Whether old_string is exactly one function (or sits inside one), with line count."""
    empty = {"is_single_function": False, "function_name": None, "function_line_count": None,
             "is_retype_risk": False}
    old = old_string or ""
    if not old.strip():
        return empty

    # Case 1: old_string itself is one top-level function def
    try:
        tree = ast.parse(old)
        tops = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        if len(tree.body) == 1 and len(tops) == 1 and tops[0].end_lineno:
            nlines = tops[0].end_lineno - tops[0].lineno + 1
            return {"is_single_function": True, "function_name": tops[0].name,
                    "function_line_count": nlines, "is_retype_risk": nlines > RETYPE_LINES}
        if len(tops) >= 2:
            return empty
    except SyntaxError:
        pass

    # Case 2: locate old_string inside file_text and find enclosing function
    if file_text and old in file_text:
        start = file_text.index(old)
        # 1-based line of the first char of old
        line_no = file_text.count("\n", 0, start) + 1
        try:
            tree = ast.parse(file_text)
        except SyntaxError:
            return empty
        best = None
        for node in _defs(tree):
            if node.end_lineno and node.lineno <= line_no <= node.end_lineno:
                span = node.end_lineno - node.lineno
                if best is None or span < best[0]:
                    best = (span, node)
        if best is None:
            return empty
        node = best[1]
        nlines = node.end_lineno - node.lineno + 1
        # old must not span more than one function: end of old also inside same node
        end_line = file_text.count("\n", 0, start + len(old) - 1) + 1
        if not (node.lineno <= end_line <= node.end_lineno):
            return empty
        return {"is_single_function": True, "function_name": node.name,
                "function_line_count": nlines, "is_retype_risk": nlines > RETYPE_LINES}

    # Case 3: old looks like a single def with possible indent noise — try wrap
    try:
        tree = ast.parse(_wrapped_module(old))
        defs = _defs(tree)
        if len(defs) == 1 and defs[0].end_lineno:
            nlines = max(1, old.count("\n") + 1)
            # prefer AST span when the snippet is the whole function text
            if old.lstrip().startswith("def ") or old.lstrip().startswith("async def "):
                nlines = defs[0].end_lineno - defs[0].lineno + 1
            return {"is_single_function": True, "function_name": defs[0].name,
                    "function_line_count": nlines, "is_retype_risk": nlines > RETYPE_LINES}
    except SyntaxError:
        pass
    return empty


def classify_edit(edit: dict) -> dict:
    kind = failure_kind(edit.get("error_text"), edit.get("status_code"))
    info = function_span_info(edit.get("old_string"), edit.get("file_text_before"))
    by_name = kind != "ok" and info["is_single_function"] and not info["is_retype_risk"]

    syntax_break = False
    source = "none"
    cmd = edit.get("next_command_text") or ""
    if kind == "ok" and syntax_break_from_command(cmd):
        syntax_break = True
        source = "run_command"
    elif kind == "ok" and edit.get("file_text_before") is not None:
        before = edit["file_text_before"]
        if ast_ok(before):
            after = apply_replacement(before, edit.get("old_string") or "", edit.get("new_string") or "")
            if after is not None and not ast_ok(after):
                syntax_break = True
                source = "replay_ast"

    return {
        "failure_kind_code": kind,
        "is_single_function": info["is_single_function"],
        "function_name": info["function_name"],
        "function_line_count": info["function_line_count"],
        "is_retype_risk": info["is_retype_risk"],
        "is_by_name_avoidable": by_name,
        "is_syntax_break": syntax_break,
        "syntax_break_source_code": source,
        "is_ast_check_catchable": bool(syntax_break and kind == "ok"),
    }


def first_fail_never_succeeded(edits: list[dict]) -> bool:
    """True if there is a failed edit and no successful edit after the first failure."""
    first_fail = next((e for e in edits if e.get("failure_kind_code") != "ok"), None)
    if first_fail is None:
        return False
    after = [e for e in edits if e.get("call_num", 0) > first_fail.get("call_num", 0)]
    return not any(e.get("failure_kind_code") == "ok" for e in after)


# --- Databricks -----------------------------------------------------------------

def _api(host: str, token: str, method: str, path: str, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        host.rstrip("/") + path, data=data, method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def sql_query(host: str, token: str, warehouse_id: str, sql: str, timeout_s: int = 300):
    st = _api(host, token, "POST", "/api/2.0/sql/statements", {
        "warehouse_id": warehouse_id, "statement": sql, "wait_timeout": "50s",
        "disposition": "INLINE", "format": "JSON_ARRAY",
    })
    sid = st["statement_id"]
    t0 = time.time()
    while st.get("status", {}).get("state") in ("PENDING", "RUNNING"):
        if time.time() - t0 > timeout_s:
            raise TimeoutError(sid)
        time.sleep(2)
        st = _api(host, token, "GET", f"/api/2.0/sql/statements/{sid}")
    if st.get("status", {}).get("state") != "SUCCEEDED":
        raise RuntimeError(json.dumps(st.get("status"))[:2000])
    cols = [c["name"] for c in st["manifest"]["schema"]["columns"]]
    return cols, st.get("result", {}).get("data_array") or []


def _parse_attrs(raw) -> dict:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def _obj(val):
    if isinstance(val, dict):
        return val
    if isinstance(val, str):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return {}
    return {}


def fetch_task_events(host: str, token: str, warehouse_id: str, labels: tuple[str, ...], tmpdir: Path) -> list[dict]:
    tmpdir.mkdir(parents=True, exist_ok=True)
    tasks: dict[tuple[str, str], dict] = {}
    total = 0
    for label in labels:
        sql = f"""
WITH meta AS (
  SELECT trace_id, tags['run_label'] AS run_label, tags['instance_id'] AS instance_id,
         tags['is_resolved'] AS is_resolved
  FROM health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata
  WHERE tags['run_label'] = '{label}'
)
SELECT m.run_label, m.instance_id, m.is_resolved,
       s.name AS span_name, s.start_time_unix_nano,
       CAST(s.status AS STRING) AS status,
       to_json(s.attributes) AS attrs
FROM health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
JOIN meta m ON s.trace_id = m.trace_id
WHERE s.name IN ('edit_file', 'read_file', 'run_command', 'write_file')
ORDER BY m.instance_id, s.start_time_unix_nano
"""
        cols, rows = sql_query(host, token, warehouse_id, sql)
        path = tmpdir / f"{label}.jsonl"
        with path.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(dict(zip(cols, r)), ensure_ascii=False) + "\n")
        total += path.stat().st_size
        if total > 200 * 1024 * 1024:
            raise RuntimeError(f"download exceeded 200 MB ({total})")
        _ingest(path, tasks)
        print(f"fetched {label}: {len(rows)} spans, {path.stat().st_size/1e6:.1f} MB (total {total/1e6:.1f})")
    return list(tasks.values())


def _ingest(path: Path, tasks: dict) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        key = (rec["run_label"], rec["instance_id"])
        task = tasks.get(key)
        if task is None:
            task = {
                "run_label": rec["run_label"], "instance_id": rec["instance_id"],
                "is_resolved": str(rec.get("is_resolved")).lower() == "true",
                "events": [],
            }
            tasks[key] = task
        attrs = _parse_attrs(rec.get("attrs"))
        inputs = _obj(attrs.get("mlflow.spanInputs"))
        outputs = _obj(attrs.get("mlflow.spanOutputs"))
        name = rec.get("span_name") or ""
        status = rec.get("status") or ""
        start = int(rec.get("start_time_unix_nano") or 0)
        if name == "read_file":
            content = str(outputs.get("content") or "") if isinstance(outputs, dict) else ""
            fp = (inputs or {}).get("filepath") if isinstance(inputs, dict) else None
            task["events"].append({"kind": "read_file", "filepath": fp, "content": content, "start_ns": start})
        elif name == "write_file":
            fp = (inputs or {}).get("filepath") if isinstance(inputs, dict) else None
            content = ""
            if isinstance(inputs, dict):
                content = str(inputs.get("content") or inputs.get("file_text") or "")
            task["events"].append({"kind": "write_file", "filepath": fp, "content": content, "start_ns": start})
        elif name == "run_command":
            text = ""
            if isinstance(outputs, dict):
                text = str(outputs.get("stdout") or "") + "\n" + str(outputs.get("stderr") or "")
            task["events"].append({"kind": "run_command", "text": text, "start_ns": start})
        elif name == "edit_file":
            err = ""
            if isinstance(outputs, dict):
                if outputs.get("diff") and outputs.get("status") != "error":
                    err = ""
                else:
                    err = str(
                        outputs.get("error_message")
                        or outputs.get("error")
                        or outputs.get("message")
                        or outputs.get("content")
                        or ""
                    )
            if not err and "ERROR" in (status or "").upper():
                blob = json.dumps(attrs).lower()
                if "not found" in blob:
                    err = "old_string not found"
                elif "occurs" in blob and "times" in blob:
                    err = "occurs N times"
                else:
                    err = "edit error"
            task["events"].append({
                "kind": "edit_file",
                "filepath": (inputs or {}).get("filepath") if isinstance(inputs, dict) else None,
                "old_string": (inputs or {}).get("old_string") if isinstance(inputs, dict) else None,
                "new_string": (inputs or {}).get("new_string") if isinstance(inputs, dict) else None,
                "error_text": err,
                "status_code": status,
                "outputs": outputs,
                "start_ns": start,
            })


def _latest_file_text(events: list[dict], filepath: str, before_ns: int) -> str | None:
    text = None
    for ev in events:
        if ev.get("start_ns", 0) >= before_ns:
            break
        if ev.get("filepath") != filepath:
            continue
        if ev["kind"] == "read_file" and ev.get("content"):
            text = ev["content"]
        elif ev["kind"] == "write_file" and ev.get("content"):
            text = ev["content"]
        elif ev["kind"] == "edit_file":
            # apply successful prior edits when we have a base
            if text is not None and not (ev.get("error_text") or "").strip():
                if "ERROR" not in (ev.get("status_code") or "").upper() or ev.get("outputs", {}).get("diff"):
                    applied = apply_replacement(text, ev.get("old_string") or "", ev.get("new_string") or "")
                    if applied is not None:
                        text = applied
    return text


def _next_command_text(events: list[dict], after_ns: int) -> str:
    for ev in events:
        if ev.get("start_ns", 0) <= after_ns:
            continue
        if ev["kind"] == "run_command":
            return ev.get("text") or ""
        if ev["kind"] in ("edit_file", "read_file", "write_file"):
            break
    return ""


def rows_from_tasks(tasks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Return (edit_rows, task_summary_rows)."""
    edit_rows = []
    task_rows = []
    for task in tasks:
        events = sorted(task["events"], key=lambda e: e.get("start_ns") or 0)
        edits_meta = []
        call_num = 0
        for ev in events:
            if ev["kind"] != "edit_file":
                continue
            call_num += 1
            fp = ev.get("filepath") or ""
            before = _latest_file_text(events, fp, ev.get("start_ns") or 0)
            nxt = _next_command_text(events, ev.get("start_ns") or 0)
            # prefer error from outputs if status error but err empty
            err = ev.get("error_text") or ""
            if not err and isinstance(ev.get("outputs"), dict):
                blob = json.dumps(ev["outputs"])
                if "not found" in blob.lower():
                    err = "old_string not found"
                elif "occurs" in blob.lower() and "times" in blob.lower():
                    err = "Target string occurs N times"
            classified = classify_edit({
                "old_string": ev.get("old_string"),
                "new_string": ev.get("new_string"),
                "filepath": fp,
                "error_text": err,
                "status_code": ev.get("status_code"),
                "file_text_before": before,
                "next_command_text": nxt,
            })
            # if status OK and outputs have diff, force ok
            if isinstance(ev.get("outputs"), dict) and ev["outputs"].get("diff"):
                classified["failure_kind_code"] = "ok"
                classified["is_by_name_avoidable"] = False
                # re-evaluate syntax only
                syn = classify_edit({
                    "old_string": ev.get("old_string"), "new_string": ev.get("new_string"),
                    "filepath": fp, "error_text": "", "status_code": "STATUS_CODE_OK",
                    "file_text_before": before, "next_command_text": nxt,
                })
                classified["is_syntax_break"] = syn["is_syntax_break"]
                classified["syntax_break_source_code"] = syn["syntax_break_source_code"]
                classified["is_ast_check_catchable"] = syn["is_ast_check_catchable"]

            row = {
                "run_label": task["run_label"],
                "run_family_code": run_family_code(task["run_label"]),
                "instance_id": task["instance_id"],
                "is_resolved": task["is_resolved"],
                "call_num": call_num,
                "filepath": fp,
                **classified,
            }
            edit_rows.append(row)
            edits_meta.append({"failure_kind_code": row["failure_kind_code"], "call_num": call_num})
        task_rows.append({
            "run_label": task["run_label"],
            "run_family_code": run_family_code(task["run_label"]),
            "instance_id": task["instance_id"],
            "is_resolved": task["is_resolved"],
            "n_edit_file": len(edits_meta),
            "n_failed": sum(1 for e in edits_meta if e["failure_kind_code"] != "ok"),
            "is_first_fail_never_succeeded": first_fail_never_succeeded(edits_meta),
        })
    return edit_rows, task_rows


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in columns})


def summarize(edit_rows: list[dict], task_rows: list[dict]) -> str:
    n = len(edit_rows)
    failed = [r for r in edit_rows if r["failure_kind_code"] != "ok"]
    by_name = sum(1 for r in edit_rows if r["is_by_name_avoidable"])
    syntax = sum(1 for r in edit_rows if r["is_syntax_break"])
    catchable = sum(1 for r in edit_rows if r["is_ast_check_catchable"])
    retype = sum(1 for r in edit_rows if r["is_retype_risk"] and r["is_single_function"])
    single = sum(1 for r in edit_rows if r["is_single_function"])
    kinds = defaultdict(int)
    for r in failed:
        kinds[r["failure_kind_code"]] += 1
    with_edits = [t for t in task_rows if t["n_edit_file"] > 0]
    first_never = sum(1 for t in with_edits if t["is_first_fail_never_succeeded"])
    lines = [
        f"edits={n} failed={len(failed)} kinds={dict(kinds)}",
        f"single_function={single} retype_risk(>80)={retype}",
        f"by_name_avoidable_failures={by_name}",
        f"syntax_breaks={syntax} ast_check_catchable={catchable}",
        f"task_runs_with_edits={len(with_edits)} first_fail_never_succeeded={first_never} "
        f"({100 * first_never / len(with_edits):.1f}% of runs with an edit)" if with_edits else "no edits",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path("analysis/by_name_edit_ast_check.csv"))
    ap.add_argument("--tasks-out", type=Path, default=Path("analysis/by_name_edit_ast_check_tasks.csv"))
    ap.add_argument("--warehouse-id", default=os.environ.get("DATABRICKS_WAREHOUSE_ID", DEFAULT_WAREHOUSE))
    ap.add_argument("--tmpdir", type=Path, default=Path("/tmp/by_name_edit_ast_check"))
    ap.add_argument("--keep-tmpdir", action="store_true")
    ap.add_argument("--from-tmpdir", action="store_true")
    a = ap.parse_args(argv)
    host, token = os.environ.get("DATABRICKS_HOST"), os.environ.get("DATABRICKS_TOKEN")
    if not a.from_tmpdir and (not host or not token):
        raise SystemExit("DATABRICKS_HOST and DATABRICKS_TOKEN are required")

    if a.from_tmpdir:
        tasks_map: dict[tuple[str, str], dict] = {}
        for p in sorted(a.tmpdir.glob("*.jsonl")):
            _ingest(p, tasks_map)
        tasks = list(tasks_map.values())
    else:
        tasks = fetch_task_events(host, token, a.warehouse_id, LABELS, a.tmpdir)

    edit_rows, task_rows = rows_from_tasks(tasks)
    write_csv(a.out, edit_rows, COLUMNS)
    task_cols = ["run_label", "run_family_code", "instance_id", "is_resolved", "n_edit_file", "n_failed",
                 "is_first_fail_never_succeeded"]
    write_csv(a.tasks_out, task_rows, task_cols)
    print(f"{len(edit_rows)} edits -> {a.out}; {len(task_rows)} tasks -> {a.tasks_out}")
    print(summarize(edit_rows, task_rows))
    if not a.keep_tmpdir and a.tmpdir.exists() and not a.from_tmpdir:
        for p in a.tmpdir.glob("*"):
            p.unlink()
        try:
            a.tmpdir.rmdir()
        except OSError:
            pass
        print(f"deleted {a.tmpdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
