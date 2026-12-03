"""CPU estimate: compaction, batched reads and answer length on recorded 31B runs (#108).

From Unity Catalog spans (warehouse 20e58799ac61f0da) for:

  devset-c31be8fix-c1..c4, devset-c31be8-c1..c4, k-c31be8-hard36

Measure per task (split by solved / unsolved in the findings):

  1) Compaction — input-token drop > 1500 between model turns (no dedicated compaction
     span appears in these traces; same rule as analysis/mlflow_scorers.py).
  2) Batched reads — runs of ≥2 consecutive read_file / read-only commands with no edit.
  3) Answer length — output-token percentiles; visible ≈ chars(message)/4, thinking ≈
     max(0, output − visible) when message is recorded.

Every number is a CPU estimate from recorded runs, not a run of a change.

    python analysis/compaction_batch_answer.py --out analysis/compaction_batch_answer.csv

Needs DATABRICKS_HOST + DATABRICKS_TOKEN (or a valid DEFAULT profile). Downloads under 200 MB.
"""
from __future__ import annotations

import argparse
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
COMPACTION_DROP = 1500
READ_ONLY_CMD = re.compile(
    r"^\s*(cat|head|tail|less|more|nl|wc|grep|egrep|fgrep|rg|sed(\s+-n)?)\b",
    re.I,
)
EDIT_KINDS = {"edit_file", "write_file", "submit_patch"}
EDIT_CMD = re.compile(r"/tmp/h/edit\.py|\bedit\.py\b|tee\s+|>>|python3?\s+-c\s+.*open\(", re.I)

TASK_COLUMNS = [
    "run_label", "instance_id", "is_resolved", "ended_code",
    "n_model_turns",
    "compaction_count", "compaction_first_turn_num", "compaction_mean_turn_num",
    "compaction_mean_seconds", "compaction_mean_seconds_before", "compaction_mean_seconds_after",
    "compaction_mean_tokens_dropped", "compaction_mean_cached_at_drop",
    "read_batch_count", "read_batch_calls_saved", "read_batch_seconds_saved",
    "read_batch_frees_3plus_calls",
    "output_token_p50", "output_token_p95", "output_token_p99", "output_token_max",
    "visible_token_p50", "visible_token_p95", "visible_token_p99", "visible_token_max",
    "thinking_token_p50", "thinking_token_p95", "thinking_token_p99", "thinking_token_max",
    "p99_cap_tokens_saved_mean",
]


def est_tokens(text: str | None) -> int:
    if not text:
        return 0
    return max(0, (len(text) + 3) // 4)


def percentile(values: list[float] | list[int], p: float) -> float | None:
    if not values:
        return None
    xs = sorted(float(v) for v in values)
    if len(xs) == 1:
        return xs[0]
    k = (len(xs) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return xs[int(k)]
    return xs[f] * (c - k) + xs[c] * (k - f)


def is_read_only_command(command: str | None) -> bool:
    if not command:
        return False
    cmd = command.strip()
    if EDIT_CMD.search(cmd):
        return False
    return bool(READ_ONLY_CMD.match(cmd))


def is_edit_event(ev: dict) -> bool:
    kind = ev.get("kind")
    if kind in EDIT_KINDS:
        return True
    if kind == "run_command" and EDIT_CMD.search(str(ev.get("command") or "")):
        return True
    return False


def is_read_event(ev: dict) -> bool:
    if ev.get("kind") == "read_file":
        return True
    if ev.get("kind") == "run_command" and is_read_only_command(ev.get("command")):
        return True
    return False


def compaction_events(events: list[dict], drop_min: int = COMPACTION_DROP) -> list[dict]:
    """Detect compaction as a large drop in model-turn input tokens (no compaction spans in these traces)."""
    turns = [e for e in events if e.get("kind") == "model_turn"]
    out = []
    for i in range(1, len(turns)):
        prev, cur = turns[i - 1], turns[i]
        prev_in, cur_in = prev.get("input_tokens"), cur.get("input_tokens")
        if not prev_in or not cur_in:
            continue
        dropped = int(prev_in) - int(cur_in)
        if dropped <= drop_min:
            continue
        nxt = turns[i + 1] if i + 1 < len(turns) else None
        out.append({
            "turn_num": i + 1,  # 1-based index of the post-drop turn
            "tokens_dropped": dropped,
            "seconds_at_drop": cur.get("seconds"),
            "seconds_before": prev.get("seconds"),
            "seconds_after": nxt.get("seconds") if nxt else None,
            "cached_token_count": int(cur.get("cached_token_count") or 0),
            "input_tokens_before": int(prev_in),
            "input_tokens_after": int(cur_in),
        })
    return out


def read_batches(events: list[dict]) -> list[dict]:
    """Runs of ≥2 consecutive read-only tools with no edit between.

    Model turns sit between every tool call in these traces, so they do not break a
    batch; only edits and other non-read tools do.
    """
    batches, cur = [], []
    for ev in events:
        if ev.get("kind") == "model_turn":
            continue
        if is_edit_event(ev):
            if len(cur) >= 2:
                batches.append(_batch_from(cur))
            cur = []
            continue
        if is_read_event(ev):
            cur.append(ev)
            continue
        # other tools (get_status, submit, skill install) break a batch
        if len(cur) >= 2:
            batches.append(_batch_from(cur))
        cur = []
    if len(cur) >= 2:
        batches.append(_batch_from(cur))
    return batches


def _batch_from(cur: list[dict]) -> dict:
    secs = [float(e["seconds"]) for e in cur if e.get("seconds") is not None]
    return {
        "n_calls": len(cur),
        "seconds_list": secs,
        "seconds_total": sum(secs) if secs else 0.0,
    }


def calls_saved_by_batching(batches: list[dict]) -> int:
    return sum(max(0, b["n_calls"] - 1) for b in batches)


def seconds_saved_by_batching(batches: list[dict]) -> float:
    """Keep the first call's seconds in each batch; save the rest."""
    saved = 0.0
    for b in batches:
        secs = b.get("seconds_list") or []
        if len(secs) >= 2:
            saved += sum(secs[1:])
        elif b["n_calls"] >= 2 and not secs:
            saved += 0.0
    return saved


def would_free_at_least_n_calls(batches: list[dict], n: int) -> bool:
    return calls_saved_by_batching(batches) >= n


def answer_length_stats(turns: list[dict]) -> dict:
    outs, visibles, thinkings = [], [], []
    for t in turns:
        out = t.get("output_tokens")
        if out is None:
            continue
        out = int(out)
        outs.append(out)
        vis = est_tokens(t.get("message"))
        visibles.append(vis)
        thinkings.append(max(0, out - vis))
    p99 = percentile(outs, 99)
    saved = None
    if p99 is not None and outs:
        saved = sum(max(0.0, o - p99) for o in outs) / len(outs)
    return {
        "output_p50": percentile(outs, 50),
        "output_p95": percentile(outs, 95),
        "output_p99": p99,
        "output_max": max(outs) if outs else None,
        "visible_p50": percentile(visibles, 50),
        "visible_p95": percentile(visibles, 95),
        "visible_p99": percentile(visibles, 99),
        "visible_max": max(visibles) if visibles else None,
        "thinking_p50": percentile(thinkings, 50),
        "thinking_p95": percentile(thinkings, 95),
        "thinking_p99": percentile(thinkings, 99),
        "thinking_max": max(thinkings) if thinkings else None,
        "p99_cap_tokens_saved_mean": saved,
    }


def summarize_task(task: dict) -> dict:
    events = task.get("events") or []
    turns = [e for e in events if e.get("kind") == "model_turn"]
    comps = compaction_events(events)
    batches = read_batches(events)
    stats = answer_length_stats(turns)

    def mean(vals):
        vals = [v for v in vals if v is not None]
        return sum(vals) / len(vals) if vals else None

    return {
        "run_label": task["run_label"],
        "instance_id": task["instance_id"],
        "is_resolved": task.get("is_resolved"),
        "ended_code": task.get("ended_code"),
        "n_model_turns": len(turns),
        "compaction_count": len(comps),
        "compaction_first_turn_num": comps[0]["turn_num"] if comps else None,
        "compaction_mean_turn_num": mean([c["turn_num"] for c in comps]),
        "compaction_mean_seconds": mean([c["seconds_at_drop"] for c in comps]),
        "compaction_mean_seconds_before": mean([c["seconds_before"] for c in comps]),
        "compaction_mean_seconds_after": mean([c["seconds_after"] for c in comps]),
        "compaction_mean_tokens_dropped": mean([c["tokens_dropped"] for c in comps]),
        "compaction_mean_cached_at_drop": mean([c["cached_token_count"] for c in comps]),
        "read_batch_count": len(batches),
        "read_batch_calls_saved": calls_saved_by_batching(batches),
        "read_batch_seconds_saved": round(seconds_saved_by_batching(batches), 3),
        "read_batch_frees_3plus_calls": would_free_at_least_n_calls(batches, 3),
        "output_token_p50": stats["output_p50"],
        "output_token_p95": stats["output_p95"],
        "output_token_p99": stats["output_p99"],
        "output_token_max": stats["output_max"],
        "visible_token_p50": stats["visible_p50"],
        "visible_token_p95": stats["visible_p95"],
        "visible_token_p99": stats["visible_p99"],
        "visible_token_max": stats["visible_max"],
        "thinking_token_p50": stats["thinking_p50"],
        "thinking_token_p95": stats["thinking_p95"],
        "thinking_token_p99": stats["thinking_p99"],
        "thinking_token_max": stats["thinking_max"],
        "p99_cap_tokens_saved_mean": stats["p99_cap_tokens_saved_mean"],
    }


# ---- Databricks fetch (mirrors context_time_two_changes.py) ---------------------------------

def _env_host_token() -> tuple[str, str]:
    host = os.environ.get("DATABRICKS_HOST", "").rstrip("/")
    token = os.environ.get("DATABRICKS_TOKEN", "")
    if not host:
        cfg = Path.home() / ".databrickscfg"
        section = None
        if cfg.exists():
            for line in cfg.read_text().splitlines():
                s = line.strip()
                if s.startswith("[") and s.endswith("]"):
                    section = s[1:-1]
                elif section == "DEFAULT" and s.lower().startswith("host"):
                    host = s.split("=", 1)[1].strip().rstrip("/")
                    break
    if host and token:
        return host, token
    # OAuth via databricks CLI DEFAULT profile (auth_type = databricks-cli)
    import subprocess
    try:
        tok = json.loads(subprocess.check_output(
            ["databricks", "auth", "token", "--profile", "DEFAULT"], text=True
        ))
        token = tok.get("access_token") or token
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
        pass
    if host and token:
        return host, token
    raise RuntimeError("Set DATABRICKS_HOST and DATABRICKS_TOKEN (or `databricks auth login --profile DEFAULT`).")


def _api(host: str, token: str, method: str, path: str, body: dict | None = None, retries: int = 4) -> dict:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                host + path,
                data=None if body is None else json.dumps(body).encode(),
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                method=method,
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read().decode())
        except Exception as exc:  # noqa: BLE001 — retry transient HTTP/chunk errors
            last = exc
            time.sleep(2 ** attempt)
    raise RuntimeError(str(last))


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
    return cols, rows


def _int(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _attr(attrs: dict, *keys):
    for k in keys:
        if k in attrs and attrs[k] is not None:
            return attrs[k]
    return None


def fetch_tasks(host: str, token: str, warehouse_id: str, labels: tuple[str, ...], tmpdir: Path) -> list[dict]:
    tmpdir.mkdir(parents=True, exist_ok=True)
    tasks: dict[tuple[str, str], dict] = {}
    bytes_total = 0
    for label in labels:
        path = tmpdir / f"{label}.jsonl"
        if path.exists() and path.stat().st_size > 0:
            bytes_total += path.stat().st_size
            _ingest(path, tasks)
            print(f"reuse {label}: {path.stat().st_size/1e6:.1f} MB (total {bytes_total/1e6:.1f})")
            continue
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
        with path.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(dict(zip(cols, r)), ensure_ascii=False) + "\n")
        bytes_total += path.stat().st_size
        if bytes_total > 200 * 1024 * 1024:
            raise RuntimeError(f"download exceeded 200 MB at {label}: {bytes_total}")
        _ingest(path, tasks)
        print(f"fetched {label}: {len(rows)} spans, {path.stat().st_size/1e6:.1f} MB (total {bytes_total/1e6:.1f})")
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
                "run_label": rec["run_label"],
                "instance_id": rec["instance_id"],
                "is_resolved": str(rec.get("is_resolved")).lower() == "true",
                "ended_code": rec.get("ended_code"),
                "events": [],
            }
            tasks[key] = task
        attrs = {}
        raw = rec.get("attrs")
        if raw:
            try:
                attrs = json.loads(raw) if isinstance(raw, str) else (raw or {})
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

        if name == rec["instance_id"] or attrs.get("gen_ai.operation.name") == "invoke_agent":
            continue

        if name == "model turn":
            in_tok = _attr(attrs, "gen_ai.usage.input_tokens")
            out_tok = _attr(attrs, "gen_ai.usage.output_tokens")
            usage = attrs.get("mlflow.chat.tokenUsage")
            if isinstance(usage, dict):
                in_tok = in_tok if in_tok is not None else usage.get("input_tokens")
                out_tok = out_tok if out_tok is not None else usage.get("output_tokens")
            msg = ""
            if isinstance(outputs, dict):
                msg = str(outputs.get("message") or "")
            task["events"].append({
                "kind": "model_turn",
                "input_tokens": _int(in_tok),
                "output_tokens": _int(out_tok),
                "cached_token_count": _int(_attr(attrs, "cached_token_count")) or 0,
                "message": msg,
                "seconds": seconds,
                "start_ns": start,
            })
        elif name == "read_file":
            task["events"].append({"kind": "read_file", "seconds": seconds, "start_ns": start})
        elif name == "run_command":
            cmd = ""
            if isinstance(inputs, dict):
                cmd = str(inputs.get("command") or "")
            task["events"].append({
                "kind": "run_command", "command": cmd, "seconds": seconds, "start_ns": start,
            })
        elif name in ("edit_file", "write_file", "submit_patch", "run_skill_script", "get_status"):
            task["events"].append({"kind": name, "seconds": seconds, "start_ns": start})


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=TASK_COLUMNS)
        w.writeheader()
        for row in rows:
            out = {}
            for k in TASK_COLUMNS:
                v = row.get(k)
                if isinstance(v, float):
                    out[k] = round(v, 4)
                elif isinstance(v, bool):
                    out[k] = "true" if v else "false"
                else:
                    out[k] = v
            w.writerow(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default="analysis/compaction_batch_answer.csv")
    p.add_argument("--warehouse", default=DEFAULT_WAREHOUSE)
    p.add_argument("--tmpdir", default="/tmp/cba-spans")
    args = p.parse_args(argv)
    host, token = _env_host_token()
    tasks = fetch_tasks(host, token, args.warehouse, LABELS, Path(args.tmpdir))
    rows = [summarize_task(t) for t in tasks]
    write_csv(Path(args.out), rows)
    n = len(rows)
    solved = [r for r in rows if r["is_resolved"]]
    unsolved = [r for r in rows if not r["is_resolved"]]
    print(f"wrote {n} rows to {args.out} (solved {len(solved)}, unsolved {len(unsolved)})")
    for label, group in (("solved", solved), ("unsolved", unsolved), ("all", rows)):
        if not group:
            continue
        with_c = sum(1 for r in group if r["compaction_count"] > 0)
        call_cap = [r for r in group if r["ended_code"] == "call_cap"]
        free3 = sum(1 for r in call_cap if r["read_batch_frees_3plus_calls"])
        print(
            f"{label}: compaction_tasks={with_c}/{len(group)} "
            f"mean_calls_saved={sum(r['read_batch_calls_saved'] for r in group)/len(group):.2f} "
            f"call_cap_free3plus={free3}/{len(call_cap)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
