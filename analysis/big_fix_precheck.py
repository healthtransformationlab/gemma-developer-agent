"""CPU pre-check of big-fix routing (E-next, docs/next-big-fix.md; #146). Not a run of the change.

The idea: issues that read as big fixes go to a path that first writes a plan of every file and function to
change, then applies all edits in one call. Three checks, with pass marks fixed in #146 before anything was
measured. The idea passes only if all three pass.

1. The switch. A cue from the issue text alone (``big_fix_cues``: five plain cues, fires when 2 or more do) flags
   at least 70% of the big-fix practice tasks and at most 20% of the small-fix ones. A big fix adds 16 or more lines
   in non-test, non-doc files of the reference patch (finding 3's ``fix_added_line_count``). Our own 93 tasks are a
   second set, for description.
2. The list. Among failed practice runs whose final patch changed some but not all of the reference's non-test
   ``.py`` files, ``find.py --issue ISSUE NAMES`` (NAMES: the first 5 ``localize.identifiers`` of the issue, as in
   finding 16), run at the task's base commit, puts a missed reference file in its top 5 in at least 50% of them.
3. The budget. At least 50% of those runs made their patch final with 4 or more tool calls and 60 or more seconds
   left (36 calls and 480 seconds: 31B-e8).

Runs: ``devset-c31be8-c1..c4`` and ``devset-c31be8fix-c1..c4`` in the Unity Catalog trace tables (warehouse
20e58799ac61f0da). Reference patches are read only to measure; nothing here ships.

    python analysis/big_fix_precheck.py --fetch DIR          # DIR/runs.jsonl, DIR/tools.jsonl (DATABRICKS_HOST/TOKEN)
    python analysis/big_fix_precheck.py --tasks TASKS_JSONL --own-tasks OWN_TASKS_JSONL \\
        --runs DIR/runs.jsonl --tools DIR/tools.jsonl --libs LIBS_DIR --find FIND_PY
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUE_PATH = ROOT / "analysis" / "big_fix_cue.csv"
RUNS_PATH = ROOT / "analysis" / "big_fix_precheck_runs.csv"
sys.dont_write_bytecode = True

# Pass marks, fixed in #146 before the run.
SWITCH_MIN_RECALL = 0.70
SWITCH_MAX_SMALL_SHARE = 0.20
LIST_MIN_SHARE = 0.50
BUDGET_MIN_SHARE = 0.50
ROOM_CALLS = 4
ROOM_SECONDS = 60
BIG_FIX_LINES = 16
MAX_CALLS = 36       # 31B-e8
MAX_SECONDS = 480    # 31B-e8: 8 minutes
TOP_K = 5
FIND_NAMES = 5       # finding 16: the first 5 identifiers of the issue

# Cue thresholds (#146): written before measuring, not tuned on reference patches.
CUE_IDENTIFIERS = 5
CUE_LIST_ITEMS = 3
CUE_PATHS = 2
CUE_ALSO = 2
CUE_FIRES_AT = 2

LABELS = tuple(f"devset-{a}-c{i}" for a in ("c31be8", "c31be8fix") for i in range(1, 5))
WAREHOUSE = "20e58799ac61f0da"
REPO_DIR = {"fastapi/fastapi": "fastapi", "Textualize/rich": "rich", "psf/requests": "requests",
            "encode/httpx": "httpx"}
NOT_COUNTED = {"run_skill_script"}  # the helper install; early_first_patch.py leaves it out the same way

TEST = re.compile(r"(?i)(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")
DOC = re.compile(r"(?i)(^|/)docs?/|\.md$|\.rst$|\.txt$")
FENCE = re.compile(r"```.*?(?:```|\Z)", re.S)
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
URL = re.compile(r"\w+://\S+|www\.\S+", re.I)
LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(?!\[[ xX]\])\S", re.M)
PATH_TOKEN = re.compile(r"[\w./~-]+")
PATH_EXT = re.compile(r"\w\.(?:py|pyi|md|rst|toml|cfg|ini|yml|yaml|json|txt|js|ts|sql|sh)$", re.I)
VERBS = (r"(?:add|adds|added|adding|introduce|introduces|introduced|introducing|implement|implements|implemented|"
         r"implementing|expose|exposes|exposed|exposing|create|creates|created|creating|new)")
NOUNS = (r"(?:parameters?|arguments?|options?|flags?|functions?|methods?|class(?:es)?|attributes?|propert(?:y|ies)|"
         r"settings?|fields?|commands?|endpoints?|hooks?|modules?|keywords?|kwargs?|apis?|decorators?|helpers?|"
         r"enums?|exceptions?|configs?|variables?)")
NEW_NAME = re.compile(rf"\b{VERBS}\b(?:\W+\w+){{0,4}}?\W+{NOUNS}\b", re.I)
ADD_SUPPORT = re.compile(r"\badd(?:s|ed|ing)?\s+support\b", re.I)
ALSO = re.compile(r"\b(?:also|additionally|in addition|as well as|furthermore|moreover)\b", re.I)

CUE_COLUMNS = ["task_set_name", "instance_id", "fix_added_line_count", "is_big_fix", "identifier_count",
               "list_item_count", "file_path_count", "is_new_name_asked", "also_count", "cue_count", "is_cue_fired"]
RUN_COLUMNS = ["run_label", "instance_id", "is_resolved", "is_big_fix", "is_cue_fired", "reference_file_count",
               "coverage_code", "missed_file_count", "missed_absent_count", "missed_files_text", "find_top5_text",
               "is_missed_in_top5", "is_missed_in_top5_plain", "is_missed_in_top5_all_names", "calls_left_count",
               "seconds_left", "is_submitted", "is_room_left"]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


identifiers = _load("bf_localize", ROOT / "analysis" / "localize.py").identifiers


# ---- patches -------------------------------------------------------------------------------------------------


def _norm(path: str) -> str:
    path = path.strip()
    for prefix in ("a/", "b/"):
        if path.startswith(prefix):
            path = path[2:]
            break
    path = path.replace("/workspace/", "", 1) if path.startswith("/workspace/") else path
    path = path[len("workspace/"):] if path.startswith("workspace/") else path
    return path[2:] if path.startswith("./") else path


def _file_bodies(patch: str):
    """[(path, body lines)] per file. A deleted file (``+++ /dev/null``) keeps its ``--- a/`` path."""
    out, cur, old, body = [], None, None, []
    for line in (patch or "").split("\n"):
        if line.startswith("--- "):
            old = line[4:].split("\t")[0].strip()
            continue
        if line.startswith("+++ "):
            if cur is not None:
                out.append((cur, body))
            new = line[4:].split("\t")[0].strip()
            cur = _norm(old if new == "/dev/null" and old else new)
            body = []
            continue
        if cur is not None:
            body.append(line)
    if cur is not None:
        out.append((cur, body))
    return out


def fix_added_line_count(patch: str) -> int:
    """Added lines in files that are neither tests nor docs (a ``.py`` file under docs/ still counts): finding 3."""
    return sum(1 for path, body in _file_bodies(patch)
               if not TEST.search(path) and not (DOC.search(path) and not path.endswith(".py"))
               for line in body if line.startswith("+"))


def patch_files(patch: str) -> set[str]:
    return {path for path, _ in _file_bodies(patch) if path and path != "/dev/null"}


def reference_files(patch: str) -> set[str]:
    """The non-test ``.py`` files a reference patch changes, creates or deletes."""
    return {f for f in patch_files(patch) if f.endswith(".py") and not TEST.search(f)}


def coverage_code(agent_patch: str | None, ref_files: set[str]) -> str:
    """How a final patch covers the reference's files. ``some_reference_files`` is a partial fix."""
    if agent_patch is None:
        return "not_recorded"
    files = patch_files(agent_patch) if agent_patch.strip() else set()
    if not files:
        return "no_patch"
    hit = files & set(ref_files)
    if ref_files and not hit:
        return "other_files_only"
    if hit == set(ref_files):
        return "all_reference_files"
    return "some_reference_files"


# ---- the switch ----------------------------------------------------------------------------------------------


def _prose(text: str) -> str:
    return COMMENT.sub(" ", FENCE.sub(" ", text or ""))


def _paths(prose: str) -> set[str]:
    out = set()
    for tok in PATH_TOKEN.findall(URL.sub(" ", prose)):
        tok = tok.strip(".-")
        tok = tok[2:] if tok.startswith("./") else tok
        if not tok:
            continue
        if PATH_EXT.search(tok) or ("/" in tok and re.search(r"\w", tok.replace("/", ""))):
            out.add(tok.rstrip("/"))
    return out


def big_fix_cues(issue_text: str) -> dict:
    """The five cues of #146 on the issue's prose, and whether the switch fires (2 or more cues)."""
    prose = _prose(issue_text)
    ids = len(identifiers(prose))
    items = len(LIST_ITEM.findall(prose))
    paths = len(_paths(prose))
    new_name = bool(NEW_NAME.search(prose) or ADD_SUPPORT.search(prose))
    also = len(ALSO.findall(prose))
    count = (ids >= CUE_IDENTIFIERS) + (items >= CUE_LIST_ITEMS) + (paths >= CUE_PATHS) + new_name + (
        also >= CUE_ALSO)
    return {"identifier_count": ids, "list_item_count": items, "file_path_count": paths,
            "is_new_name_asked": new_name, "also_count": also, "cue_count": int(count),
            "is_cue_fired": count >= CUE_FIRES_AT}


def switch_scores(rows) -> dict:
    tp = sum(1 for r in rows if r["is_big_fix"] and r["is_cue_fired"])
    fn = sum(1 for r in rows if r["is_big_fix"] and not r["is_cue_fired"])
    fp = sum(1 for r in rows if not r["is_big_fix"] and r["is_cue_fired"])
    tn = sum(1 for r in rows if not r["is_big_fix"] and not r["is_cue_fired"])
    return {"tp": tp, "fn": fn, "fp": fp, "tn": tn,
            "recall": tp / (tp + fn) if tp + fn else 0.0,
            "small_share": fp / (fp + tn) if fp + tn else 0.0,
            "precision": tp / (tp + fp) if tp + fp else 0.0}


def switch_passes(scores: dict) -> bool:
    return scores["recall"] >= SWITCH_MIN_RECALL and scores["small_share"] <= SWITCH_MAX_SMALL_SHARE


def share_passes(k: int, n: int, mark: float = 0.5) -> bool:
    return n > 0 and k / n >= mark


# ---- the budget ----------------------------------------------------------------------------------------------


def budget_left(tool_spans, root_start_ns: int, root_end_ns: int, max_calls: int = MAX_CALLS,
                max_seconds: int = MAX_SECONDS) -> dict:
    """Calls and seconds left when the patch became final: at the last ``submit_patch`` (counted as a call), or at
    the run's end when it never submitted. The helper install (``run_skill_script``) is not counted."""
    calls = [s for s in sorted(tool_spans, key=lambda s: int(s["st"])) if s["name"] not in NOT_COUNTED]
    submits = [i for i, s in enumerate(calls) if s["name"] == "submit_patch"]
    if submits:
        used = submits[-1] + 1
        seconds = (int(calls[submits[-1]]["st"]) - int(root_start_ns)) / 1e9
    else:
        used = len(calls)
        seconds = (int(root_end_ns) - int(root_start_ns)) / 1e9
    return {"calls_left_count": max_calls - used, "seconds_left": round(max_seconds - seconds, 1),
            "is_submitted": bool(submits)}


def has_room(calls_left: int, seconds_left: float) -> bool:
    return calls_left >= ROOM_CALLS and seconds_left >= ROOM_SECONDS


# ---- download ------------------------------------------------------------------------------------------------

RUNS_SQL = """
select m.trace_id, m.tags['run_label'] as run_label, m.tags['instance_id'] as instance_id,
       m.tags['is_resolved'] as is_resolved, m.tags['ended_code'] as ended_code,
       s.start_time_unix_nano as root_start_ns, s.end_time_unix_nano as root_end_ns,
       to_json(s.attributes:['mlflow.spanOutputs']) as outputs
from health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata m
inner join health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
  on s.trace_id = m.trace_id and s.name = m.tags['instance_id']
where m.tags['run_label'] in ({labels})
"""
TOOLS_SQL = """
select s.trace_id, s.name, s.start_time_unix_nano as st
from health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
inner join health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata m on m.trace_id = s.trace_id
where m.tags['run_label'] in ({labels}) and s.name <> 'model turn' and s.name <> m.tags['instance_id']
"""


def _api(host: str, token: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(host.rstrip("/") + path, method="POST" if body else "GET",
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def sql_rows(sql: str, warehouse_id: str = WAREHOUSE):
    """Every row of one statement, following result chunks (compaction_batch_answer.sql_query reads one chunk)."""
    host, token = os.environ.get("DATABRICKS_HOST"), os.environ.get("DATABRICKS_TOKEN")
    if not host or not token:
        raise SystemExit("DATABRICKS_HOST and DATABRICKS_TOKEN must be set")
    st = _api(host, token, "/api/2.0/sql/statements", {"warehouse_id": warehouse_id, "statement": sql,
                                                         "wait_timeout": "50s", "disposition": "INLINE",
                                                         "format": "JSON_ARRAY"})
    while st["status"]["state"] in ("PENDING", "RUNNING"):
        time.sleep(3)
        st = _api(host, token, f"/api/2.0/sql/statements/{st['statement_id']}")
    if st["status"]["state"] != "SUCCEEDED":
        raise SystemExit(json.dumps(st["status"])[:1000])
    cols = [c["name"] for c in st["manifest"]["schema"]["columns"]]
    res = st.get("result", {})
    while True:
        for row in res.get("data_array") or []:
            yield dict(zip(cols, row))
        nxt = res.get("next_chunk_internal_link")
        if not nxt:
            break
        res = _api(host, token, nxt)


def fetch(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    labels = ", ".join(f"'{x}'" for x in LABELS)
    for name, sql in (("runs", RUNS_SQL), ("tools", TOOLS_SQL)):
        n = 0
        with open(out_dir / f"{name}.jsonl", "w") as f:
            for row in sql_rows(sql.format(labels=labels)):
                f.write(json.dumps(row) + "\n")
                n += 1
        print(f"{name}: {n} rows -> {out_dir / f'{name}.jsonl'}")


# ---- find.py at the base commit ------------------------------------------------------------------------------


def _checkout(clone: Path, commit: str) -> str | None:
    archive = subprocess.run(["git", "-C", str(clone), "archive", commit, "--", ":(glob)**/*.py"],
                             capture_output=True, check=False)
    if archive.returncode != 0:
        return None
    td = tempfile.mkdtemp(prefix="bigfix-")
    subprocess.run(["tar", "-x", "-C", td], input=archive.stdout, check=True)
    return td


def find_tops(find, root: str, issue_text: str) -> dict:
    """Top-5 files for the primary call (--issue, first 5 names) and the two descriptive variants."""
    names_all = identifiers(issue_text)
    names = names_all[:FIND_NAMES]
    primary = [r[0] for r in find.rank_for_issue(root, names, issue_text)][:TOP_K]
    plain = []
    if names:
        found = find.scan(root, names)
        plain = [r[2] for r in ([r for r in found if not r[0]] or found)][:TOP_K]
    every = [r[0] for r in find.rank_for_issue(root, names_all, issue_text)][:TOP_K]
    return {"primary": primary, "plain": plain, "all_names": every, "names": names}


# ---- the run -------------------------------------------------------------------------------------------------


def _jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def _patch_of(outputs_json: str | None) -> str | None:
    """The ``patch`` field of a root span's outputs, or None when it is not recorded."""
    if not outputs_json:
        return None
    try:
        out = json.loads(outputs_json)
        if isinstance(out, str):
            out = json.loads(out)
    except json.JSONDecodeError:
        return None
    if not isinstance(out, dict) or "patch" not in out:
        return None
    return out["patch"] or ""


def _b(x: bool) -> str:
    return "true" if x else "false"


def cue_rows(tasks, task_set: str) -> list[dict]:
    rows = []
    for t in tasks:
        cues = big_fix_cues(t["problem_statement"])
        added = fix_added_line_count(t["patch"])
        rows.append({"task_set_name": task_set, "instance_id": t["instance_id"], "fix_added_line_count": added,
                     "is_big_fix": added >= BIG_FIX_LINES, **cues})
    return rows


def run(tasks_path, own_tasks_path, runs_path, tools_path, libs_dir, find_path) -> dict:
    find = _load("bf_find", Path(find_path))
    practice = _jsonl(tasks_path)
    own = _jsonl(own_tasks_path)
    cues = cue_rows(practice, "practice") + cue_rows(own, "own")
    by_task = {t["instance_id"]: t for t in practice}
    cue_of = {r["instance_id"]: r for r in cues if r["task_set_name"] == "practice"}

    tools = defaultdict(list)
    for s in _jsonl(tools_path):
        tools[s["trace_id"]].append(s)
    runs = [r for r in _jsonl(runs_path) if r["run_label"] in LABELS]

    tops, roots, unchecked_tasks = {}, {}, set()
    try:
        for iid in sorted({r["instance_id"] for r in runs}):
            t = by_task[iid]
            root = _checkout(Path(libs_dir) / REPO_DIR[t["repo"]], t["base_commit"])
            if root is None:
                unchecked_tasks.add(iid)
                continue
            roots[iid] = root
            tops[iid] = find_tops(find, root, t["problem_statement"])
        rows = []
        for r in sorted(runs, key=lambda r: (r["run_label"], r["instance_id"])):
            iid, t = r["instance_id"], by_task[r["instance_id"]]
            ref = reference_files(t["patch"])
            patch = _patch_of(r.get("outputs"))
            code = coverage_code(patch, ref)
            missed = sorted(ref - patch_files(patch)) if code == "some_reference_files" else []
            top = tops.get(iid)
            absent = [f for f in missed if iid in roots and not (Path(roots[iid]) / f).exists()]
            budget = budget_left(tools.get(r["trace_id"], []), r["root_start_ns"], r["root_end_ns"])

            def hit(key, top=top, missed=missed):
                return "" if top is None or not missed else _b(any(f in top[key] for f in missed))

            rows.append({
                "run_label": r["run_label"], "instance_id": iid, "is_resolved": _b(r["is_resolved"] == "true"),
                "is_big_fix": _b(cue_of[iid]["is_big_fix"]), "is_cue_fired": _b(cue_of[iid]["is_cue_fired"]),
                "reference_file_count": len(ref), "coverage_code": code, "missed_file_count": len(missed),
                "missed_absent_count": len(absent), "missed_files_text": ";".join(missed),
                "find_top5_text": ";".join(top["primary"]) if top else "",
                "is_missed_in_top5": hit("primary"), "is_missed_in_top5_plain": hit("plain"),
                "is_missed_in_top5_all_names": hit("all_names"),
                "calls_left_count": budget["calls_left_count"], "seconds_left": budget["seconds_left"],
                "is_submitted": _b(budget["is_submitted"]),
                "is_room_left": _b(has_room(budget["calls_left_count"], budget["seconds_left"])),
            })
    finally:
        for td in roots.values():
            shutil.rmtree(td, ignore_errors=True)

    with open(CUE_PATH, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CUE_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows({k: (_b(v) if isinstance(v, bool) else v) for k, v in r.items()} for r in cues)
    with open(RUNS_PATH, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=RUN_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return summarize(cues, rows, unchecked_tasks)


def summarize(cues, rows, unchecked_tasks=()) -> dict:
    out = {}
    for task_set in ("practice", "own"):
        sub = [r for r in cues if r["task_set_name"] == task_set]
        s = switch_scores(sub)
        out[f"switch_{task_set}"] = s
        print(f"step 1 switch, {task_set} ({len(sub)} tasks; {s['tp'] + s['fn']} big, {s['fp'] + s['tn']} small): "
              f"big flagged {s['tp']}/{s['tp'] + s['fn']} (recall {s['recall']:.2f}), small flagged "
              f"{s['fp']}/{s['fp'] + s['tn']} ({s['small_share']:.2f}), precision {s['precision']:.2f}"
              + (f" -> {'PASS' if switch_passes(s) else 'FAIL'}" if task_set == "practice" else " (description)"))
        for key, fires in (("identifier_count", lambda v: v >= CUE_IDENTIFIERS),
                           ("list_item_count", lambda v: v >= CUE_LIST_ITEMS),
                           ("file_path_count", lambda v: v >= CUE_PATHS), ("is_new_name_asked", bool),
                           ("also_count", lambda v: v >= CUE_ALSO)):
            big = sum(1 for r in sub if r["is_big_fix"] and fires(r[key]))
            small = sum(1 for r in sub if not r["is_big_fix"] and fires(r[key]))
            print(f"    cue {key}: big {big}/{s['tp'] + s['fn']}, small {small}/{s['fp'] + s['tn']}")
    failed = [r for r in rows if r["is_resolved"] == "false"]
    codes = defaultdict(int)
    for r in failed:
        codes[r["coverage_code"]] += 1
    print(f"failed practice runs: {len(failed)} of {len(rows)}; coverage {dict(sorted(codes.items()))}")
    partial = [r for r in failed if r["coverage_code"] == "some_reference_files"]
    checked = [r for r in partial if r["is_missed_in_top5"] != ""]
    hits = sum(1 for r in checked if r["is_missed_in_top5"] == "true")
    out["list"] = {"partial": len(partial), "checked": len(checked), "hits": hits}
    print(f"step 2 list: missed file in find.py top 5 in {hits}/{len(checked)} partial-fix runs "
          f"({hits / len(checked) if checked else 0:.2f}); {len(partial) - len(checked)} not checked "
          f"(tasks without a base commit: {sorted(unchecked_tasks)}) -> "
          f"{'PASS' if share_passes(hits, len(checked), LIST_MIN_SHARE) else 'FAIL'}")
    for key in ("is_missed_in_top5_plain", "is_missed_in_top5_all_names"):
        k = sum(1 for r in checked if r[key] == "true")
        print(f"    variant {key}: {k}/{len(checked)}")
    all_new = sum(1 for r in checked if r["missed_absent_count"] == r["missed_file_count"])
    print(f"    runs whose every missed file is created by the reference (cannot be ranked): {all_new}")
    room = sum(1 for r in partial if r["is_room_left"] == "true")
    out["budget"] = {"partial": len(partial), "room": room}
    print(f"step 3 budget: {room}/{len(partial)} partial-fix runs final with >= {ROOM_CALLS} calls and "
          f">= {ROOM_SECONDS} s left ({room / len(partial) if partial else 0:.2f}) -> "
          f"{'PASS' if share_passes(room, len(partial), BUDGET_MIN_SHARE) else 'FAIL'}")
    for name, sel in (("big-fix tasks", lambda r: r["is_big_fix"] == "true"),
                      ("switch fires", lambda r: r["is_cue_fired"] == "true")):
        p = [r for r in partial if sel(r)]
        c = [r for r in p if r["is_missed_in_top5"] != ""]
        print(f"    subset {name}: partial {len(p)}; list {sum(r['is_missed_in_top5'] == 'true' for r in c)}/{len(c)};"
              f" budget {sum(r['is_room_left'] == 'true' for r in p)}/{len(p)}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", type=Path, help="download runs.jsonl and tools.jsonl into this folder, then stop")
    ap.add_argument("--tasks")
    ap.add_argument("--own-tasks")
    ap.add_argument("--runs")
    ap.add_argument("--tools")
    ap.add_argument("--libs")
    ap.add_argument("--find", default=str(ROOT / "skills" / "edit-fallback" / "scripts" / "find.py"))
    a = ap.parse_args(argv)
    if a.fetch:
        fetch(a.fetch)
        return 0
    missing = [k for k in ("tasks", "own_tasks", "runs", "tools", "libs") if not getattr(a, k)]
    if missing:
        ap.error("missing " + ", ".join("--" + m.replace("_", "-") for m in missing))
    run(a.tasks, a.own_tasks, a.runs, a.tools, a.libs, a.find)
    return 0


if __name__ == "__main__":
    sys.exit(main())
