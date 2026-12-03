"""#114: per-run hardware table and per-task-set idea result cells.

Build ``analysis/run_hardware.csv`` (one row per run label) and fill the per-set
columns on ``analysis/ideas.csv``. Hardware is derived in order: Colab
``nvidia-smi`` / gpu_samples evidence, then trace tags, then label conventions;
otherwise ``unknown``.

    python analysis/run_hardware.py              # write run_hardware.csv from UC
    python analysis/run_hardware.py --ideas      # also fill ideas.csv set columns

Needs DATABRICKS_HOST + DATABRICKS_TOKEN (or DEFAULT profile). CPU / SQL only.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "analysis" / "run_hardware.csv"
IDEAS_PATH = ROOT / "analysis" / "ideas.csv"
DEFAULT_WAREHOUSE = "20e58799ac61f0da"

HARDWARE_COLUMNS = [
    "run_label",
    "task_set_code",
    "agent_name",
    "hardware_code",
    "max_tool_call_count",
    "max_time_minutes_count",
    "task_count",
    "solved_count",
    "avg_task_seconds",
    "p90_task_seconds",
]

SET_COLUMNS = [
    "practice_result_text",
    "nlp25_result_text",
    "hard36_result_text",
    "leaderboard_result_text",
    "is_consistent_code",
]

# idea_id -> mapping of set -> (base_labels, change_labels) or special leaderboard text
# Labels may be chunked; aggregates sum solved/total across matching labels.


def hardware_from_label(run_label: str) -> str:
    label = (run_label or "").strip()
    if label.startswith("k-"):
        return "kaggle_4xl4"
    if "colab-l4" in label:
        return "colab_l4"
    if re.match(r"^devset-m31b", label):
        return "modal_a100"
    return "unknown"


def hardware_from_nvidia_smi(line: str | None) -> str:
    text = (line or "").upper()
    if "A100" in text:
        return "colab_a100"
    if re.search(r"\bL4\b", text):
        return "colab_l4"
    return "unknown"


def hardware_from_colab_evidence(run_dir: Path | None) -> str:
    """Read nvidia-smi from colab.log under a Colab output dir. gpu_samples alone is not enough."""
    if run_dir is None or not run_dir.exists():
        return "unknown"
    candidates = [
        run_dir / "colab.log",
        run_dir / "working" / "colab.log",
    ]
    # When the path is the working/ folder from a Colab download, colab.log sits one level up.
    if run_dir.name == "working":
        candidates.append(run_dir.parent / "colab.log")
    for path in candidates:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            if "NVIDIA" not in line.upper():
                continue
            code = hardware_from_nvidia_smi(line)
            if code != "unknown":
                return code
    return "unknown"


# Labels with Colab A100 evidence on disk (nvidia-smi in colab.log) or the recorded A100 hard36 pass.
KNOWN_HARDWARE_FROM_EVIDENCE: dict[str, str] = {
    "c31be8-hard36": "colab_a100",
    "devset-exp025-c1": "colab_a100",
    "devset-exp025-c2": "colab_a100",
    "devset-exp025-c3": "colab_a100",
    "devset-exp025-c4": "colab_a100",
}


def resolve_hardware(
    *,
    run_label: str,
    nvidia_smi_line: str | None = None,
    tags: dict | None = None,
) -> str:
    from_log = hardware_from_nvidia_smi(nvidia_smi_line)
    if from_log != "unknown":
        return from_log
    tags = tags or {}
    for key in ("hardware_code", "hardware", "platform_name", "gpu", "machine"):
        raw = (tags.get(key) or "").strip().lower()
        if not raw:
            continue
        if "a100" in raw and "modal" in raw:
            return "modal_a100"
        if "a100" in raw and ("colab" in raw or "kaggle" not in raw):
            return "colab_a100"
        if raw in {"colab_a100", "colab_l4", "kaggle_4xl4", "modal_a100"}:
            return raw
        if "4xl4" in raw or "4x l4" in raw or "kaggle" in raw:
            return "kaggle_4xl4"
        if "l4" in raw and "colab" in raw:
            return "colab_l4"
        if "modal" in raw:
            return "modal_a100"
    return hardware_from_label(run_label)


def task_set_code(run_label: str, tags: dict | None = None) -> str:
    tags = tags or {}
    tagged = (tags.get("task_set_code") or "").strip()
    if tagged in {"practice", "nlp25", "hard36", "screen24", "thin39", "big48", "e4b23"}:
        return tagged
    label = run_label or ""
    if "hard36" in label:
        return "hard36"
    if "nlp25" in label:
        return "nlp25"
    if re.search(r"k-screen-\d", label) or "screen24" in label:
        return "screen24"
    if "thin39" in label:
        return "thin39"
    if "cpubbig-48" in label or "big48" in label:
        return "big48"
    if "e4b" in label and ("all-k" in label or "e4b23" in label or "devset-e4b" in label):
        return "e4b23"
    if label.startswith("devset-") or "exp025" in label or "cpubtests" in label:
        return "practice"
    if label.startswith("c31b") or label.startswith("cpub") or label.startswith("e8"):
        # bare nlp25 already caught; remaining c31b* without nlp25/hard36 → practice chunks not
        return "practice" if "-c" in label else "unknown"
    return "unknown"


def format_set_cell(
    base_solved,
    base_total,
    base_labels: list[str],
    base_hardware: str,
    change_solved,
    change_total,
    change_labels: list[str],
    change_hardware: str,
) -> str:
    """Paired cell: both sides must share the same task count (common tasks)."""
    if base_solved is None or change_solved is None or not base_total or not change_total:
        return ""
    if int(base_total) != int(change_total):
        return ""
    common = int(base_total)
    base_lab = ",".join(base_labels) if base_labels else "-"
    change_lab = ",".join(change_labels) if change_labels else "-"
    bh = base_hardware or "unknown"
    ch = change_hardware or "unknown"
    return (
        f"{base_solved}/{common} -> {change_solved}/{common} "
        f"({base_lab}; {bh} -> {change_lab}; {ch})"
    )


def format_unfinished(solved: int, ran: int, expected: int, run_label: str) -> str:
    return f"unfinished ({ran} of {expected}; {run_label} solved {solved})"


# Expected finished size for a task-set code (single-label runs).
EXPECTED_SET_SIZE = {
    "nlp25": 25,
    "hard36": 36,
    "screen24": 24,
    "thin39": 39,
    "big48": 48,
    "e4b23": 23,
    "practice": 129,
}


def direction_from_pair(base_solved, change_solved) -> str | None:
    if base_solved is None or change_solved is None:
        return None
    if change_solved > base_solved:
        return "up"
    if change_solved < base_solved:
        return "down"
    return "flat"


def consistency_code(directions: list[str]) -> str:
    dirs = [d for d in directions if d]
    if len(dirs) <= 1:
        return "one_set"
    return "yes" if len(set(dirs)) == 1 else "no"


def _env_host_token() -> tuple[str, str]:
    host = os.environ.get("DATABRICKS_HOST", "").rstrip("/")
    token = os.environ.get("DATABRICKS_TOKEN", "")
    if host and token:
        return host, token
    cfg = Path.home() / ".databrickscfg"
    if cfg.exists():
        section = None
        vals: dict[str, str] = {}
        for line in cfg.read_text().splitlines():
            if line.startswith("["):
                section = line.strip()[1:-1]
                continue
            if section == "DEFAULT" and "=" in line:
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip()
        host = (vals.get("host") or "").rstrip("/")
        token = vals.get("token") or ""
        if host and token:
            return host, token
    # fall back to compaction helper
    sys.path.insert(0, str(ROOT / "analysis"))
    from compaction_batch_answer import _env_host_token as cba_creds  # type: ignore

    return cba_creds()


def _api(host: str, token: str, method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        host + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode())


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
    rows = st.get("result", {}).get("data_array") or []
    return cols, rows


def fetch_run_rows(host: str, token: str, warehouse_id: str) -> list[dict]:
    # Deduplicate by (run_label, instance_id): a reload can leave two rows per task.
    sql = """
WITH per_task AS (
  SELECT
    tags['run_label'] AS run_label,
    tags['instance_id'] AS instance_id,
    any_value(tags['agent_name']) AS agent_name,
    any_value(tags['task_set_code']) AS task_set_tag,
    any_value(tags['platform_name']) AS platform_name,
    any_value(tags['hardware']) AS hardware_tag,
    any_value(tags['gpu']) AS gpu_tag,
    any_value(tags['machine']) AS machine_tag,
    max(CASE WHEN tags['is_resolved'] = 'true' THEN 1 ELSE 0 END) AS is_solved,
    max(trace_id) AS trace_id
  FROM health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata
  WHERE tags['run_label'] IS NOT NULL AND tags['run_label'] <> ''
  GROUP BY tags['run_label'], tags['instance_id']
),
meta AS (
  SELECT
    run_label,
    any_value(agent_name) AS agent_name,
    any_value(task_set_tag) AS task_set_tag,
    any_value(platform_name) AS platform_name,
    any_value(hardware_tag) AS hardware_tag,
    any_value(gpu_tag) AS gpu_tag,
    any_value(machine_tag) AS machine_tag,
    count(*) AS task_count,
    sum(is_solved) AS solved_count
  FROM per_task
  GROUP BY run_label
),
root AS (
  SELECT
    d.run_label AS run_label,
    (s.end_time_unix_nano - s.start_time_unix_nano) / 1e9 AS seconds
  FROM health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
  JOIN per_task d ON s.trace_id = d.trace_id
  WHERE s.parent_span_id IS NULL OR s.parent_span_id = ''
),
secs AS (
  SELECT run_label,
         avg(seconds) AS avg_task_seconds,
         approx_percentile(seconds, 0.9) AS p90_task_seconds
  FROM root
  GROUP BY run_label
)
SELECT m.run_label, m.agent_name, m.task_set_tag, m.platform_name, m.hardware_tag,
       m.gpu_tag, m.machine_tag, m.task_count, m.solved_count,
       s.avg_task_seconds, s.p90_task_seconds
FROM meta m
LEFT JOIN secs s ON m.run_label = s.run_label
ORDER BY m.run_label
"""
    cols, rows = sql_query(host, token, warehouse_id, sql, timeout_s=300)
    out = []
    for row in rows:
        rec = dict(zip(cols, row))
        tags = {
            "task_set_code": rec.get("task_set_tag") or "",
            "platform_name": rec.get("platform_name") or "",
            "hardware": rec.get("hardware_tag") or "",
            "gpu": rec.get("gpu_tag") or "",
            "machine": rec.get("machine_tag") or "",
        }
        label = rec["run_label"]
        out.append({
            "run_label": label,
            "task_set_code": task_set_code(label, tags),
            "agent_name": rec.get("agent_name") or "",
            "hardware_code": resolve_hardware(run_label=label, tags=tags),
            "max_tool_call_count": "",
            "max_time_minutes_count": "",
            "task_count": int(float(rec["task_count"] or 0)),
            "solved_count": int(float(rec["solved_count"] or 0)),
            "avg_task_seconds": round(float(rec["avg_task_seconds"]), 3) if rec.get("avg_task_seconds") not in (None, "") else "",
            "p90_task_seconds": round(float(rec["p90_task_seconds"]), 3) if rec.get("p90_task_seconds") not in (None, "") else "",
        })
    return out


def apply_budget_hints(rows: list[dict]) -> None:
    """Fill max_tool_call_count / max_time_minutes_count from known label conventions when blank."""
    hints = [
        (re.compile(r"c31be8|devset-c31be8|e8fix|e8fn|exp025|c31be8fix"), 36, 8.0),
        (re.compile(r"calls50"), 50, 8.0),
        (re.compile(r"c32t6|c31bg"), 32, 6.0),
        (re.compile(r"devset-m31be|c31be-nlp25$"), 36, 5.0),
        (re.compile(r"^cpub|devset-cpub"), 28, 8.0),
        (re.compile(r"k-screen"), 36, 8.0),
        (re.compile(r"think2k"), 36, 8.0),
    ]
    for row in rows:
        if row["max_tool_call_count"] and row["max_time_minutes_count"]:
            continue
        label = row["run_label"]
        for pat, calls, minutes in hints:
            if pat.search(label):
                if not row["max_tool_call_count"]:
                    row["max_tool_call_count"] = calls
                if not row["max_time_minutes_count"]:
                    row["max_time_minutes_count"] = minutes
                break


def write_hardware_csv(rows: list[dict], path: Path = OUT_PATH) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HARDWARE_COLUMNS, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in HARDWARE_COLUMNS})


def _chunk_matches(by_label: dict[str, dict], lab: str) -> list[str]:
    """Exact label, else only ``lab-cN`` chunks (not ``lab-r2-cN`` or other suffixes)."""
    if lab in by_label:
        return [lab]
    pat = re.compile(rf"^{re.escape(lab)}-c\d+$")
    return sorted(k for k in by_label if pat.match(k))


def _chunk_key(label: str) -> str | None:
    m = re.search(r"-c(\d+)$", label or "")
    return m.group(1) if m else None


def _sum_labels(by_label: dict[str, dict], labels: list[str]) -> tuple[int | None, int | None, list[str], str]:
    found: list[str] = []
    for lab in labels:
        found.extend(_chunk_matches(by_label, lab))
    found = sorted(set(found))
    if not found:
        return None, None, [], ""
    solved = sum(int(by_label[k]["solved_count"]) for k in found)
    total = sum(int(by_label[k]["task_count"]) for k in found)
    hardwares = {by_label[k]["hardware_code"] for k in found}
    hardware = hardwares.pop() if len(hardwares) == 1 else ("mixed" if hardwares else "unknown")
    return solved, total, found, hardware


def pair_common_tasks(
    by_label: dict[str, dict],
    base_labels: list[str],
    change_labels: list[str],
    *,
    expected_size: int | None = None,
) -> tuple[str, str | None]:
    """Compare base and change on the same tasks only.

    Chunked runs pair by ``-cN`` where both chunks have the same task_count.
    A single-label run short of ``expected_size`` is ``unfinished (n of N)`` with no arrow.
    """
    base_found: list[str] = []
    change_found: list[str] = []
    for lab in base_labels:
        base_found.extend(_chunk_matches(by_label, lab))
    for lab in change_labels:
        change_found.extend(_chunk_matches(by_label, lab))
    base_found = sorted(set(base_found))
    change_found = sorted(set(change_found))
    if not base_found or not change_found:
        return "", None

    base_chunks = { _chunk_key(k): k for k in base_found if _chunk_key(k) }
    change_chunks = { _chunk_key(k): k for k in change_found if _chunk_key(k) }

    if base_chunks and change_chunks:
        common_keys = sorted(set(base_chunks) & set(change_chunks))
        paired_base: list[str] = []
        paired_change: list[str] = []
        for key in common_keys:
            bl, cl = base_chunks[key], change_chunks[key]
            bt = int(by_label[bl]["task_count"])
            ct = int(by_label[cl]["task_count"])
            if bt == ct and bt > 0:
                paired_base.append(bl)
                paired_change.append(cl)
        if not paired_base:
            return "", None
        bs = sum(int(by_label[k]["solved_count"]) for k in paired_base)
        cs = sum(int(by_label[k]["solved_count"]) for k in paired_change)
        common = sum(int(by_label[k]["task_count"]) for k in paired_base)
        bh = {by_label[k]["hardware_code"] for k in paired_base}
        ch = {by_label[k]["hardware_code"] for k in paired_change}
        base_hw = bh.pop() if len(bh) == 1 else ("mixed" if bh else "unknown")
        change_hw = ch.pop() if len(ch) == 1 else ("mixed" if ch else "unknown")
        text = format_set_cell(bs, common, paired_base, base_hw, cs, common, paired_change, change_hw)
        return text, direction_from_pair(bs, cs)

    # Single-label (or unmatched) arms.
    if len(base_found) == 1 and len(change_found) == 1:
        bl, cl = base_found[0], change_found[0]
        bt = int(by_label[bl]["task_count"])
        ct = int(by_label[cl]["task_count"])
        bs = int(by_label[bl]["solved_count"])
        cs = int(by_label[cl]["solved_count"])
        if expected_size:
            if ct < expected_size:
                return format_unfinished(cs, ct, expected_size, cl), None
            if bt < expected_size:
                return format_unfinished(bs, bt, expected_size, bl), None
        if bt != ct:
            return "", None
        text = format_set_cell(
            bs, bt, [bl], by_label[bl]["hardware_code"],
            cs, ct, [cl], by_label[cl]["hardware_code"],
        )
        return text, direction_from_pair(bs, cs)

    # Fall back: totals only when they already match.
    bs, bt, bl, bh = _sum_labels(by_label, base_labels)
    cs, ct, cl, ch = _sum_labels(by_label, change_labels)
    if expected_size and ct is not None and ct < expected_size and cl:
        return format_unfinished(cs or 0, ct, expected_size, cl[0]), None
    text = format_set_cell(bs, bt, bl, bh, cs, ct, cl, ch)
    return text, direction_from_pair(bs, cs)


def fill_ideas_set_columns(ideas_path: Path, hardware_rows: list[dict]) -> None:
    by_label = {r["run_label"]: r for r in hardware_rows}

    def cell(
        base_labels: list[str],
        change_labels: list[str],
        *,
        expected_size: int | None = None,
    ) -> tuple[str, str | None]:
        return pair_common_tasks(
            by_label, base_labels, change_labels, expected_size=expected_size
        )

    # Spec pairs: base/change labels per set. Cells are paired on common tasks only.
    specs: dict[str, dict] = {
        "our-31b-vs-public-solves": {
            "practice": (["devset-c31be8"], ["devset-cpub"]),
            "nlp25": (["c31be8-nlp25"], ["cpub-nlp25"]),
            "hard36": (["c31be8-hard36"], ["cpub-hard36"]),
            "leaderboard": "0.17 -> 0.15 (58486057 vs 58448837)",
            "lb_dir": "down",
        },
        "give-31b-8-minutes": {
            "practice": (["devset-m31be"], ["devset-c31be8"]),
            "nlp25": (["c31be-nlp25"], ["c31be8-nlp25"]),
            "leaderboard": "0.12 -> 0.17 (58406723 -> 58486057; other changes too)",
            "lb_dir": "up",
        },
        "from-traces-write-refused-outside-workspace": {
            "practice": (["devset-c31be8"], ["devset-c31be8fix"]),
            "nlp25": (["c31be8-nlp25"], ["e8fix-nlp25"]),
            "leaderboard": "pending (58685342; 31B-e8-fix-c32t6)",
        },
        "calls-36-to-50-hard36": {
            "nlp25": (["c31be8-nlp25"], ["c31be8-calls50-nlp25"]),
            "hard36": (["k-c31be8-hard36"], ["k-c31be8-calls50-hard36"]),
            "leaderboard": "timed out (58622854)",
        },
        # Patchsmith: kept-repair-policy is merged into this row (no separate cells).
        "exp025-vs-e8fix-practice": {
            "practice": (["devset-c31be8fix"], ["devset-exp025"]),
            "nlp25_unfinished": ("repair-nlp25", 25),
        },
        "thinking-budget-2048": {
            "nlp25": (["c31be8-nlp25"], ["c31be8-think2k-nlp25"]),
        },
        "function-ranking-find": {
            "nlp25": (["e8fix-nlp25"], ["e8fn-nlp25"]),
        },
        "several-things-rule": {
            "practice_text": (
                "14/48 -> 14/48 (public bundle without rule -> devset-cpubbig-48; "
                "finding; hardware unknown)"
            ),
            "practice_dir": "flat",
        },
        "show-existing-tests": {
            # 7→9 is within 2 tasks (noise); verdict is no_clear_move → No difference shown.
            "practice_text": (
                "7/39 -> 9/39 (5-min 31B-e Modal -> devset-c31bt-thin39; finding 7 / E13)"
            ),
            "practice_dir": "flat",
        },
        "same-agent-twice": {
            "practice": (["devset-cpub"], ["devset-cpub-r2"]),
            "leaderboard": "0.17 then timed out (58486057 vs 58575084)",
            "lb_dir": "flat",
        },
        "time-safe-settings": {
            "leaderboard": "0.17 then timed out (58486057 vs 58575084)",
        },
        "import-hint": {
            "nlp25": (["c31be8-nlp25"], ["c31be8-imp-nlp25"]),
        },
        "c31bg-six-minutes": {
            "nlp25_unfinished": ("c31bg-nlp25", 25),
        },
        "forced-test-before-submit": {
            "practice": (["devset-cpub"], ["devset-cpubtests"]),
        },
        "localize-first-prompt": {
            "practice_text": "3/23 -> 4/23 (entry 1 -> entry 4; e4b23)",
            "practice_dir": "flat",
            "leaderboard": "0.05 -> 0.05 (58290615 vs entry 4)",
            "lb_dir": "flat",
        },
        "screen-reproduce-context": {
            # Screening runs (not a paired base→change); listed for hardware, no arrow / no Repeats.
            "practice_text": "",
        },
    }

    with ideas_path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    fieldnames = list(rows[0].keys()) if rows else []
    for col in SET_COLUMNS:
        if col not in fieldnames:
            fieldnames.append(col)
    for row in rows:
        for col in SET_COLUMNS:
            row[col] = ""

    expected_for_set = {
        "practice": None,  # chunk pairing
        "nlp25": 25,
        "hard36": 36,
    }

    def apply(idea_id: str, mapping: dict) -> None:
        row = next((r for r in rows if r["idea_id"] == idea_id), None)
        if row is None:
            return
        dirs: list[str] = []
        for set_name, col in (
            ("practice", "practice_result_text"),
            ("nlp25", "nlp25_result_text"),
            ("hard36", "hard36_result_text"),
        ):
            if set_name not in mapping:
                continue
            base, change = mapping[set_name]
            text, direction = cell(
                list(base), list(change), expected_size=expected_for_set.get(set_name)
            )
            row[col] = text
            if direction:
                dirs.append(direction)
        if mapping.get("nlp25_unfinished"):
            label, expected = mapping["nlp25_unfinished"]
            if label in by_label:
                rr = by_label[label]
                row["nlp25_result_text"] = format_unfinished(
                    int(rr["solved_count"]), int(rr["task_count"]), expected, label
                )
            # unfinished: no direction → does not affect Repeats
        if mapping.get("practice_text") is not None and mapping.get("practice_text") != "":
            row["practice_result_text"] = mapping["practice_text"]
            if mapping.get("practice_dir"):
                dirs.append(mapping["practice_dir"])
        if mapping.get("leaderboard"):
            row["leaderboard_result_text"] = mapping["leaderboard"]
            if mapping.get("lb_dir"):
                dirs.append(mapping["lb_dir"])
        row["is_consistent_code"] = consistency_code(dirs)

    for idea_id, mapping in specs.items():
        apply(idea_id, mapping)

    # Screen runs belong to screen-reproduce-context (not localize-first).
    for r in rows:
        if r["idea_id"] == "screen-reproduce-context":
            parts = []
            for i in range(1, 5):
                lab = f"k-screen-{i}"
                if lab in by_label:
                    rr = by_label[lab]
                    parts.append(f"{lab} {rr['solved_count']}/{rr['task_count']}")
            if parts:
                r["practice_result_text"] = "screen24: " + "; ".join(parts) + " (kaggle_4xl4)"
            r["is_consistent_code"] = ""  # listing only; not a paired comparison

    # Merge kept-repair-policy into exp025 row: clear its set cells.
    for r in rows:
        if r["idea_id"] == "kept-repair-policy":
            for col in SET_COLUMNS:
                r[col] = ""
            r["result_text"] = (
                "Merged into exp025-vs-e8fix-practice: Patchsmith repair policy is that row."
            )
            r["clear_direction_code"] = "no_clear_move"

    with ideas_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fieldnames})


def hardware_comparison_text(rows: list[dict]) -> str:
    by = {r["run_label"]: r for r in rows}
    a = by.get("c31be8-hard36")
    k = by.get("k-c31be8-hard36")
    if not a or not k:
        return "Hardware comparison unavailable: missing c31be8-hard36 or k-c31be8-hard36."
    return (
        f"Same agent on hard36: Colab A100 `c31be8-hard36` solved {a['solved_count']} of {a['task_count']} "
        f"(avg {a['avg_task_seconds']} s, p90 {a['p90_task_seconds']} s; hardware {a['hardware_code']}) against "
        f"Kaggle 4xL4 `k-c31be8-hard36` solved {k['solved_count']} of {k['task_count']} "
        f"(avg {k['avg_task_seconds']} s, p90 {k['p90_task_seconds']} s; hardware {k['hardware_code']}). "
        f"Time-limit decisions must use Kaggle 4xL4 seconds."
    )


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--warehouse", default=DEFAULT_WAREHOUSE)
    p.add_argument("--ideas", action="store_true", help="also fill ideas.csv set columns")
    p.add_argument("--comparison", action="store_true", help="print A100 vs 4xL4 hard36 comparison")
    p.add_argument(
        "--from-csv",
        action="store_true",
        help="read analysis/run_hardware.csv instead of querying UC (no recompute of timings)",
    )
    args = p.parse_args(argv)
    if args.from_csv:
        with OUT_PATH.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        print(f"Loaded {len(rows)} runs from {OUT_PATH}")
    else:
        host, token = _env_host_token()
        rows = fetch_run_rows(host, token, args.warehouse)
        for row in rows:
            if row["run_label"].startswith("k-"):
                row["hardware_code"] = "kaggle_4xl4"
            elif re.match(r"^devset-m31b", row["run_label"]):
                row["hardware_code"] = "modal_a100"
            elif row["hardware_code"] == "unknown":
                evidenced = KNOWN_HARDWARE_FROM_EVIDENCE.get(row["run_label"])
                if evidenced:
                    row["hardware_code"] = evidenced
        apply_budget_hints(rows)
        write_hardware_csv(rows)
        print(f"Wrote {len(rows)} runs to {OUT_PATH}")
    if args.ideas:
        fill_ideas_set_columns(IDEAS_PATH, rows)
        print(f"Updated set columns on {IDEAS_PATH}")
    if args.comparison or True:
        print(hardware_comparison_text(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
