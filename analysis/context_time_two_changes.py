"""CPU estimate: function-scoped reads and restart-after-first-edit (#92).

From Unity Catalog spans for the named 31B-e8 runs, reconstruct how input tokens grow, fit
turn seconds against input tokens, and estimate peak-token and time savings for two changes:

  (1) each read_file returns only the enclosing function (ast on recorded text, else line counts)
  (2) after the first edit_file, the conversation restarts with the issue plus a 150-word handover

Every number is a CPU estimate from recorded runs, not a run of the change.

    python analysis/context_time_two_changes.py --out analysis/context_time_two_changes.csv

Needs DATABRICKS_HOST, DATABRICKS_TOKEN; warehouse default 20e58799ac61f0da.
Downloads stay under 200 MB; temp files under --tmpdir are deleted on success.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import math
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
OVERFLOW_RE = re.compile(
    r"contextwindowexceedederror|max_model_len|maximum context length|context window exceeded",
    re.I,
)
COLUMNS = [
    "run_label", "run_family_code", "instance_id", "is_resolved", "ended_code",
    "n_model_turns", "peak_input_tokens", "mean_input_tokens",
    "is_context_overflow",
    "read_file_input_token_share", "run_command_input_token_share", "prior_thought_input_token_share",
    "thoughts_resent_code",
    "seconds_per_1k_input_tokens",
    "fn_read_peak_input_tokens", "fn_read_tokens_saved_at_peak", "fn_read_seconds_saved",
    "fn_read_method_code",
    "restart_peak_input_tokens", "restart_tokens_saved_at_peak", "restart_seconds_saved",
    "restart_applied", "handover_word_count",
]


def est_tokens(text: str | None) -> int:
    if not text:
        return 0
    return max(0, (len(text) + 3) // 4)


def run_family_code(run_label: str) -> str:
    # leaderboard agent labels are literally "devset-c31be8fix-c*"
    if "c31be8fix" in run_label:
        return "scratch_fix"
    if run_label.startswith("k-") or "hard36" in run_label:
        return "hard36"
    return "c31be8"


def is_context_overflow_text(text: str | None) -> bool:
    return bool(text and OVERFLOW_RE.search(text))


def enclosing_function_text(
    content: str,
    prefer_line: int | None = None,
    start_line: int | None = None,
    end_line: int | None = None,
) -> tuple[str, str]:
    """Return (text, method_code) where method_code is ast or line_count."""
    if content is None:
        content = ""
    # Strip optional "N|" line prefixes some readers add
    lines = content.splitlines()
    stripped = []
    for ln in lines:
        m = re.match(r"^\s*\d+\|\s?(.*)$", ln)
        stripped.append(m.group(1) if m else ln)
    body = "\n".join(stripped)
    try:
        tree = ast.parse(body)
    except SyntaxError:
        tree = None
    if tree is not None:
        target = prefer_line
        if target is None and start_line is not None and end_line is not None:
            target = (int(start_line) + int(end_line)) // 2
        if target is None:
            target = 1
        # Map prefer_line as 1-based within the read content
        best = None
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.end_lineno and node.lineno <= target <= node.end_lineno:
                    span = node.end_lineno - node.lineno
                    if best is None or span < best[0]:
                        best = (span, node.lineno, node.end_lineno)
            elif isinstance(node, ast.ClassDef):
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if child.end_lineno and child.lineno <= target <= child.end_lineno:
                            span = child.end_lineno - child.lineno
                            if best is None or span < best[0]:
                                best = (span, child.lineno, child.end_lineno)
        if best is not None:
            _, a, b = best
            return "\n".join(stripped[a - 1:b]), "ast"
        # whole read is one top-level def
        defs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        if len(defs) == 1 and getattr(defs[0], "end_lineno", None):
            a, b = defs[0].lineno, defs[0].end_lineno
            return "\n".join(stripped[a - 1:b]), "ast"
    if start_line is not None and end_line is not None and int(end_line) >= int(start_line):
        n = int(end_line) - int(start_line) + 1
        return "\n".join([""] * (n - 1) + [""]), "line_count"
    return body, "line_count"


def fit_seconds_per_input_token(xs: list[float], ys: list[float]) -> tuple[float, float, int]:
    """Ordinary least squares: y = intercept + slope * x. Returns (slope, intercept, n)."""
    pairs = [(float(x), float(y)) for x, y in zip(xs, ys) if x is not None and y is not None
             and not (isinstance(x, float) and math.isnan(x)) and not (isinstance(y, float) and math.isnan(y))]
    n = len(pairs)
    if n < 2:
        return 0.0, 0.0, n
    mx = sum(x for x, _ in pairs) / n
    my = sum(y for _, y in pairs) / n
    var = sum((x - mx) ** 2 for x, _ in pairs)
    if var == 0:
        return 0.0, my, n
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    slope = cov / var
    return slope, my - slope * mx, n


def thoughts_seem_resent(turns: list[dict], tol_ratio: float = 0.35) -> bool:
    """True when each turn's *growth* matches prior output tokens + new tool tokens (history kept)."""
    if len(turns) < 2:
        return False
    ok, checked = 0, 0
    for i in range(1, len(turns)):
        prev, cur = turns[i - 1], turns[i]
        if prev.get("input_tokens") is None or cur.get("input_tokens") is None:
            continue
        added = est_tokens_from_chars(cur.get("read_chars", 0)) + est_tokens_from_chars(cur.get("cmd_chars", 0))
        expected_growth = (prev.get("output_tokens") or 0) + added
        growth = (cur["input_tokens"] or 0) - (prev["input_tokens"] or 0)
        checked += 1
        if expected_growth <= 0:
            continue
        if abs(growth - expected_growth) / expected_growth <= tol_ratio:
            ok += 1
    return checked >= 2 and ok / checked >= 0.6


def est_tokens_from_chars(n: int | None) -> int:
    return max(0, (int(n or 0) + 3) // 4)


def token_shares(turns: list[dict]) -> dict:
    """Share of a late turn's recorded input attributed to cumulative read/cmd/prior thoughts.

    Uses the last turn that has input_tokens (some final turns omit usage).
    """
    empty = {"read_file_input_token_share": None, "run_command_input_token_share": None,
             "prior_thought_input_token_share": None}
    if not turns:
        return empty
    idx = next((i for i in range(len(turns) - 1, -1, -1) if turns[i].get("input_tokens")), None)
    if idx is None:
        return empty
    denom = turns[idx]["input_tokens"] or 0
    if denom <= 0:
        return empty
    upto = turns[: idx + 1]
    read_c = sum(int(t.get("read_chars") or 0) for t in upto)
    cmd_c = sum(int(t.get("cmd_chars") or 0) for t in upto)
    thought_tok = sum(est_tokens(t.get("message") or "") for t in upto[:-1])
    read_t, cmd_t = est_tokens_from_chars(read_c), est_tokens_from_chars(cmd_c)
    return {
        "read_file_input_token_share": min(1.0, read_t / denom),
        "run_command_input_token_share": min(1.0, cmd_t / denom),
        "prior_thought_input_token_share": min(1.0, thought_tok / denom),
    }


def _read_replacement(event: dict) -> tuple[str, str, int]:
    content = event.get("content") or ""
    start = event.get("start_line")
    end = event.get("end_line")
    prefer = None
    if start is not None and end is not None:
        prefer = (int(start) + int(end)) // 2 - int(start) + 1  # line within the snippet
    text, how = enclosing_function_text(content, prefer_line=prefer, start_line=start, end_line=end)
    return text, how, est_tokens(content) - est_tokens(text)


def simulate_function_reads(events: list[dict], base_input0: int | None = None) -> dict:
    """Replay events replacing each read_file output with the enclosing function."""
    methods = set()
    # Build per-turn recorded input and the cumulative read-token savings still in the window
    turn_inputs = []
    cum_save = 0
    first_in = None
    for ev in events:
        if ev["kind"] == "read_file":
            _, how, saved = _read_replacement(ev)
            methods.add(how)
            cum_save += max(0, saved)
        elif ev["kind"] == "model_turn":
            recorded = ev.get("input_tokens")
            if first_in is None and recorded is not None:
                first_in = recorded
            if recorded is None:
                continue
            estimated = max(0, recorded - cum_save)
            turn_inputs.append((recorded, estimated, ev.get("seconds")))
    if not turn_inputs:
        return {"peak_input_tokens": None, "tokens_saved_at_peak": 0, "seconds_saved_tokens": 0,
                "read_method_code": "none", "turn_estimates": []}
    peak_rec = max(r for r, _, _ in turn_inputs)
    # peak after: the estimated input on the turn that had the recorded peak (or max estimated)
    peak_est = max(e for _, e, _ in turn_inputs)
    # prefer the estimated value at the recorded-peak turn
    for r, e, _ in turn_inputs:
        if r == peak_rec:
            peak_est = e
            break
    tokens_saved_sum = sum(max(0, r - e) for r, e, _ in turn_inputs)
    method = "none" if not methods else ("mixed" if len(methods) > 1 else next(iter(methods)))
    return {
        "peak_input_tokens": peak_est,
        "tokens_saved_at_peak": max(0, peak_rec - peak_est),
        "seconds_saved_tokens": tokens_saved_sum,  # multiply by slope outside
        "read_method_code": method,
        "turn_estimates": turn_inputs,
        "peak_recorded": peak_rec,
    }


def _handover_note(message: str, words: int = 150) -> str:
    toks = (message or "").split()
    return " ".join(toks[:words])


def simulate_restart_after_edit(
    events: list[dict], issue_text: str, handover_words: int = 150
) -> dict:
    """After first edit_file, later turns keep only issue + handover (+ new material from that point)."""
    first_edit_idx = next((i for i, e in enumerate(events) if e["kind"] == "edit_file"), None)
    recorded_peak = max((e.get("input_tokens") or 0) for e in events if e["kind"] == "model_turn") or 0
    if first_edit_idx is None:
        return {"peak_input_tokens": recorded_peak or None, "tokens_saved_at_peak": 0,
                "seconds_saved_tokens": 0, "restart_applied": False, "handover_word_count": 0,
                "turn_estimates": []}

    # handover from the last model message before the edit
    prior_msgs = [e.get("message") or "" for e in events[:first_edit_idx] if e["kind"] == "model_turn"]
    handover = _handover_note(prior_msgs[-1] if prior_msgs else "", handover_words)
    handover_n = len(handover.split()) if handover else 0
    restart_base = est_tokens(issue_text) + est_tokens(handover)

    # material after the edit that re-enters the new conversation
    turn_estimates = []
    post_extra = 0
    for i, ev in enumerate(events):
        if ev["kind"] == "model_turn":
            recorded = ev.get("input_tokens")
            if recorded is None:
                continue
            if i < first_edit_idx:
                estimated = recorded
            else:
                estimated = restart_base + post_extra
            turn_estimates.append((recorded, estimated, ev.get("seconds")))
            if i >= first_edit_idx:
                # this turn's answer becomes history for later turns
                post_extra += ev.get("output_tokens") or est_tokens(ev.get("message") or "")
        elif i > first_edit_idx and ev["kind"] in ("read_file", "run_command", "write_file",
                                                     "run_skill_script", "get_status", "edit_file",
                                                     "submit_patch"):
            if ev["kind"] == "read_file":
                post_extra += est_tokens(ev.get("content") or "")
            elif ev["kind"] == "run_command":
                post_extra += est_tokens(ev.get("stdout") or ev.get("content") or "")
            else:
                post_extra += est_tokens(json.dumps(ev.get("content") or ev.get("stdout") or "")[:2000])

    if not turn_estimates:
        return {"peak_input_tokens": None, "tokens_saved_at_peak": 0, "seconds_saved_tokens": 0,
                "restart_applied": True, "handover_word_count": handover_n, "turn_estimates": []}
    peak_rec = max(r for r, _, _ in turn_estimates)
    peak_est = max(e for _, e, _ in turn_estimates)
    for r, e, _ in turn_estimates:
        if r == peak_rec:
            peak_est = e
            break
    tokens_saved_sum = sum(max(0, r - e) for r, e, _ in turn_estimates)
    return {
        "peak_input_tokens": peak_est,
        "tokens_saved_at_peak": max(0, peak_rec - peak_est),
        "seconds_saved_tokens": tokens_saved_sum,
        "restart_applied": True,
        "handover_word_count": handover_n,
        "turn_estimates": turn_estimates,
        "peak_recorded": peak_rec,
    }


def _turns_for_shares(events: list[dict]) -> list[dict]:
    """Collapse events into model-turn rows with tool chars accumulated since the previous turn."""
    turns: list[dict] = []
    pending_read = pending_cmd = 0
    for ev in events:
        if ev["kind"] == "read_file":
            pending_read += len(ev.get("content") or "")
        elif ev["kind"] == "run_command":
            pending_cmd += len(ev.get("stdout") or ev.get("content") or "")
        elif ev["kind"] == "model_turn":
            turns.append({
                "input_tokens": ev.get("input_tokens"),
                "output_tokens": ev.get("output_tokens"),
                "read_chars": pending_read,
                "cmd_chars": pending_cmd,
                "message": ev.get("message") or "",
                "seconds": ev.get("seconds"),
            })
            pending_read = pending_cmd = 0
    return turns


def task_row(meta: dict, events: list[dict], seconds_per_input_token: float) -> dict:
    turns = _turns_for_shares(events)
    inputs = [t["input_tokens"] for t in turns if t.get("input_tokens") is not None]
    peak = max(inputs) if inputs else None
    mean_in = (sum(inputs) / len(inputs)) if inputs else None
    shares = token_shares(turns)
    resent = thoughts_seem_resent(turns)
    overflow = is_context_overflow_text(meta.get("error_blob") or "")
    fn = simulate_function_reads(events)
    rs = simulate_restart_after_edit(events, meta.get("issue_text") or "", handover_words=150)
    slope = float(seconds_per_input_token or 0.0)

    def secs(saved_tokens: int) -> float | None:
        return round(slope * saved_tokens, 3) if slope else 0.0

    return {
        "run_label": meta["run_label"],
        "run_family_code": run_family_code(meta["run_label"]),
        "instance_id": meta["instance_id"],
        "is_resolved": bool(meta.get("is_resolved")),
        "ended_code": meta.get("ended_code"),
        "n_model_turns": len(turns),
        "peak_input_tokens": peak,
        "mean_input_tokens": round(mean_in, 1) if mean_in is not None else None,
        "is_context_overflow": overflow,
        "read_file_input_token_share": _round(shares["read_file_input_token_share"]),
        "run_command_input_token_share": _round(shares["run_command_input_token_share"]),
        "prior_thought_input_token_share": _round(shares["prior_thought_input_token_share"]),
        "thoughts_resent_code": "yes" if resent else "no",
        "seconds_per_1k_input_tokens": round(slope * 1000, 4),
        "fn_read_peak_input_tokens": fn["peak_input_tokens"],
        "fn_read_tokens_saved_at_peak": fn["tokens_saved_at_peak"],
        "fn_read_seconds_saved": secs(fn["seconds_saved_tokens"]),
        "fn_read_method_code": fn["read_method_code"],
        "restart_peak_input_tokens": rs["peak_input_tokens"],
        "restart_tokens_saved_at_peak": rs["tokens_saved_at_peak"],
        "restart_seconds_saved": secs(rs["seconds_saved_tokens"]),
        "restart_applied": rs["restart_applied"],
        "handover_word_count": rs["handover_word_count"],
    }


def _round(x):
    return None if x is None else round(float(x), 4)


# --- Databricks fetch -----------------------------------------------------------------

def _api(host: str, token: str, method: str, path: str, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        host.rstrip("/") + path, data=data, method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def sql_query(host: str, token: str, warehouse_id: str, sql: str, timeout_s: int = 300) -> tuple[list[str], list]:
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
    rows = st.get("result", {}).get("data_array") or []
    # EXTERNAL chunks? INLINE only for now
    return cols, rows


def fetch_events(host: str, token: str, warehouse_id: str, labels: tuple[str, ...], tmpdir: Path) -> list[dict]:
    """Download compact events per run_label into tmpdir; return list of task dicts with events."""
    tmpdir.mkdir(parents=True, exist_ok=True)
    tasks: dict[tuple[str, str], dict] = {}
    bytes_total = 0
    for label in labels:
        sql = f"""
WITH meta AS (
  SELECT trace_id,
         tags['run_label'] AS run_label,
         tags['instance_id'] AS instance_id,
         tags['is_resolved'] AS is_resolved,
         tags['ended_code'] AS ended_code
  FROM health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata
  WHERE tags['run_label'] = '{label}'
)
SELECT m.run_label, m.instance_id, m.is_resolved, m.ended_code,
       s.name AS span_name,
       s.start_time_unix_nano,
       s.end_time_unix_nano,
       to_json(s.attributes) AS attrs
FROM health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
JOIN meta m ON s.trace_id = m.trace_id
ORDER BY m.instance_id, s.start_time_unix_nano
"""
        cols, rows = sql_query(host, token, warehouse_id, sql)
        path = tmpdir / f"{label}.jsonl"
        with path.open("w", encoding="utf-8") as f:
            for r in rows:
                rec = dict(zip(cols, r))
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        bytes_total += path.stat().st_size
        if bytes_total > 200 * 1024 * 1024:
            raise RuntimeError(f"download exceeded 200 MB at {label}: {bytes_total}")
        _ingest_label_file(path, tasks)
        print(f"fetched {label}: {len(rows)} spans, {path.stat().st_size/1e6:.1f} MB (total {bytes_total/1e6:.1f})")
    return list(tasks.values())


def _ingest_label_file(path: Path, tasks: dict) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        key = (rec["run_label"], rec["instance_id"])
        task = tasks.get(key)
        if task is None:
            task = {
                "run_label": rec["run_label"],
                "instance_id": rec["instance_id"],
                "is_resolved": str(rec.get("is_resolved")).lower() == "true",
                "ended_code": rec.get("ended_code"),
                "issue_text": "",
                "error_blob": "",
                "events": [],
            }
            tasks[key] = task
        attrs = {}
        raw = rec.get("attrs")
        if raw:
            try:
                attrs = json.loads(raw) if isinstance(raw, str) else raw
            except json.JSONDecodeError:
                attrs = {}
        name = rec.get("span_name") or ""
        start = int(rec.get("start_time_unix_nano") or 0)
        end = int(rec.get("end_time_unix_nano") or 0)
        seconds = (end - start) / 1e9 if end and start and end >= start else None
        inputs = attrs.get("mlflow.spanInputs") or {}
        outputs = attrs.get("mlflow.spanOutputs") or {}
        if isinstance(inputs, str):
            try:
                inputs = json.loads(inputs)
            except json.JSONDecodeError:
                inputs = {}
        if isinstance(outputs, str):
            try:
                outputs = json.loads(outputs)
            except json.JSONDecodeError:
                outputs = {}

        # root agent span: name == instance_id
        if name == rec["instance_id"] or attrs.get("gen_ai.operation.name") == "invoke_agent":
            if isinstance(inputs, dict):
                task["issue_text"] = str(inputs.get("issue") or task["issue_text"] or "")
            blob_parts = [json.dumps(outputs), json.dumps(attrs)]
            task["error_blob"] = "\n".join(blob_parts)
            continue

        if name == "model turn":
            in_tok = attrs.get("gen_ai.usage.input_tokens")
            out_tok = attrs.get("gen_ai.usage.output_tokens")
            if in_tok is None and isinstance(attrs.get("mlflow.chat.tokenUsage"), dict):
                in_tok = attrs["mlflow.chat.tokenUsage"].get("input_tokens")
                out_tok = attrs["mlflow.chat.tokenUsage"].get("output_tokens")
            msg = ""
            if isinstance(outputs, dict):
                msg = str(outputs.get("message") or "")
            task["events"].append({
                "kind": "model_turn", "input_tokens": _int(in_tok), "output_tokens": _int(out_tok),
                "message": msg, "seconds": seconds, "start_ns": start,
            })
        elif name == "read_file":
            content = ""
            if isinstance(outputs, dict):
                content = str(outputs.get("content") or "")
            task["events"].append({
                "kind": "read_file",
                "content": content,
                "start_line": _int((inputs or {}).get("start_line")) if isinstance(inputs, dict) else None,
                "end_line": _int((inputs or {}).get("end_line")) if isinstance(inputs, dict) else None,
                "start_ns": start,
            })
        elif name == "run_command":
            stdout = ""
            if isinstance(outputs, dict):
                stdout = str(outputs.get("stdout") or outputs.get("content") or "")
            task["events"].append({"kind": "run_command", "stdout": stdout, "content": stdout, "start_ns": start})
        elif name in ("edit_file", "write_file", "run_skill_script", "submit_patch", "get_status"):
            task["events"].append({
                "kind": name,
                "filepath": (inputs or {}).get("filepath") if isinstance(inputs, dict) else None,
                "content": outputs if not isinstance(outputs, dict) else json.dumps(outputs)[:4000],
                "stdout": (outputs or {}).get("stdout") if isinstance(outputs, dict) else None,
                "start_ns": start,
            })


def _int(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def rows_from_tasks(tasks: list[dict], slope: float | None = None) -> tuple[list[dict], float, int]:
    xs, ys = [], []
    for t in tasks:
        for ev in t["events"]:
            if ev["kind"] == "model_turn" and ev.get("input_tokens") is not None and ev.get("seconds") is not None:
                xs.append(ev["input_tokens"])
                ys.append(ev["seconds"])
    if slope is None:
        slope, _, n_fit = fit_seconds_per_input_token(xs, ys)
    else:
        n_fit = len(xs)
    out = []
    for t in tasks:
        meta = {
            "run_label": t["run_label"], "instance_id": t["instance_id"],
            "is_resolved": t["is_resolved"], "ended_code": t["ended_code"],
            "issue_text": t.get("issue_text") or "", "error_blob": t.get("error_blob") or "",
        }
        # events already time-ordered from SQL
        out.append(task_row(meta, t["events"], seconds_per_input_token=slope))
    return out, slope, n_fit


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in COLUMNS})


def summarize(rows: list[dict]) -> str:
    lines = []
    for solved in (True, False):
        group = [r for r in rows if r["is_resolved"] is solved]
        label = "solved" if solved else "unsolved"
        if not group:
            lines.append(f"{label}: none")
            continue
        def avg(key):
            vals = [r[key] for r in group if r.get(key) is not None]
            return sum(vals) / len(vals) if vals else None
        n_over = sum(1 for r in group if r["is_context_overflow"])
        n_over_fn = sum(1 for r in group if r["is_context_overflow"] and (r.get("fn_read_peak_input_tokens") or 0) < (r.get("peak_input_tokens") or 0))
        # overflow avoided only if estimated peak would leave room; for these errors it's input+12k out vs 32k
        # report count of overflow tasks where estimated peak drops
        lines.append(
            f"{label} n={len(group)}: peak {avg('peak_input_tokens'):.0f} -> "
            f"fn_read {avg('fn_read_peak_input_tokens'):.0f} / restart {avg('restart_peak_input_tokens'):.0f}; "
            f"overflow {n_over}; "
            f"sec saved fn_read {avg('fn_read_seconds_saved'):.1f}, restart {avg('restart_seconds_saved'):.1f}"
        )
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path("analysis/context_time_two_changes.csv"))
    ap.add_argument("--warehouse-id", default=os.environ.get("DATABRICKS_WAREHOUSE_ID", DEFAULT_WAREHOUSE))
    ap.add_argument("--tmpdir", type=Path, default=Path("/tmp/context_time_two_changes"))
    ap.add_argument("--keep-tmpdir", action="store_true")
    ap.add_argument("--from-tmpdir", action="store_true", help="reuse already-fetched jsonl in tmpdir")
    a = ap.parse_args(argv)
    host = os.environ.get("DATABRICKS_HOST")
    token = os.environ.get("DATABRICKS_TOKEN")
    if not a.from_tmpdir and (not host or not token):
        raise SystemExit("DATABRICKS_HOST and DATABRICKS_TOKEN are required")

    if a.from_tmpdir:
        tasks_map: dict[tuple[str, str], dict] = {}
        for p in sorted(a.tmpdir.glob("*.jsonl")):
            _ingest_label_file(p, tasks_map)
        tasks = list(tasks_map.values())
    else:
        tasks = fetch_events(host, token, a.warehouse_id, LABELS, a.tmpdir)

    rows, slope, n_fit = rows_from_tasks(tasks)
    write_csv(a.out, rows)
    print(f"{len(rows)} tasks -> {a.out}")
    print(f"fit: {slope * 1000:.4f} seconds per 1k input tokens (n_turns={n_fit})")
    print(summarize(rows))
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
