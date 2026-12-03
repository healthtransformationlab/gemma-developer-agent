"""First wrong decision in failed 31B runs, and prompt rules checked by mechanism (#125).

CPU estimate from recorded runs, not a run of the change. For every failed run of

  devset-c31be8fix-c1..c4, devset-c31be8-c1..c4, k-c31be8-hard36   (294 runs, 78 solved)

this names the first decision that made success unlikely, one of ``CATEGORIES``, from the run's tool spans
(Unity Catalog ``ops_agent_trace``, warehouse 20e58799ac61f0da), its final patch, and the files and functions the
reference fix changes. Then, for each rule in ``RULES``, it counts the failures whose first wrong decision the rule
would plausibly have changed (mechanism) and the solved runs whose path it would have interrupted (harm). A rule is
kept when it changes at least ``MIN_CHANGED`` failures and interrupts at most ``MAX_INTERRUPTED`` solved runs
(ADR 0004 draft, #122).

    python analysis/first_wrong_decision.py            # classify, write analysis/first_wrong_decision.csv, print
    python analysis/first_wrong_decision.py --build --spans S.jsonl --meta M.jsonl --refs R.jsonl --patches P.jsonl

``--build`` rebuilds ``analysis/first_wrong_decision_runs.csv`` (one row per run) from downloads that stay out of
the repository: ``--meta`` one JSON line per run (trace_id, run_label, instance_id, is_resolved, ended_code);
``--spans`` one per tool span (trace_id, name, st, en, sc, fp, sl, el, old_s, cmd, ost, oerr, oout, ec), the query in
``spans_sql()``; ``--refs`` one per task (instance_id, patch: the reference fix, base_sources: {path: source at the
base commit}, base_exists: {path written by an agent: bool}); ``--patches`` one per run (run_label, instance_id,
patch: the final patch the grader saw). ``--passable`` names the practice tasks whose reference passes or that
some recorded run solved (finding 2); the hard36 tasks all passed both controls when the set was built (#54).
The reference patches and base sources come from the task files (practice set), the upstream repositories at each
fix's parent commit (hard36 fastapi and open-navigator, the latter mapped by ``to_workspace``) and
``aids/onav-scenarios`` with the scenario patch reversed (the civic_hub tasks); that download step is not scripted.
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import re
import shlex
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS_PATH = ROOT / "analysis" / "first_wrong_decision_runs.csv"
OUT_PATH = ROOT / "analysis" / "first_wrong_decision.csv"

LABELS = (
    "devset-c31be8fix-c1", "devset-c31be8fix-c2", "devset-c31be8fix-c3", "devset-c31be8fix-c4",
    "devset-c31be8-c1", "devset-c31be8-c2", "devset-c31be8-c3", "devset-c31be8-c4",
    "k-c31be8-hard36",
)
CATEGORIES = (
    "wrong_file", "right_file_wrong_function", "kept_searching_after_right_function", "edit_too_late",
    "edit_failed_unrecovered", "incomplete_multi_place_patch", "other",
)
CAPPED = {"call_cap", "time_cap"}
NEAR_CAP_CALLS = 32      # of the 36-call budget: a run that ended itself this late was ended by the budget warning
FREE_TOOLS = {"submit_patch", "get_status"}
TOOLS = {"read_file", "edit_file", "write_file", "run_command", "run_skill_script", "submit_patch", "get_status"}
READ_WINDOW = 5          # a read "sees" a fix location when it covers a changed line, give or take this many lines
READ_LINES = 150         # read_file returns at most 150 lines
MIN_CHANGED = 8
MAX_INTERRUPTED = 2
MIN_LOOKS = 3            # reads or searches between first seeing a fix line and the first edit that a rule would cut
TEST_PATH = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")

SPANS_SQL = """
with m as (select trace_id from coding_agent_trace_metadata where tags['run_label'] in ({labels})),
t as (select s.trace_id, s.name, s.start_time_unix_nano st, s.end_time_unix_nano en, s.status.code sc,
  try_variant_get(s.attributes,'$["mlflow.spanInputs"]','string') i,
  try_variant_get(s.attributes,'$["mlflow.spanOutputs"]','string') o
  from coding_agent_otel_spans s inner join m on s.trace_id=m.trace_id where s.name <> 'model turn')
select trace_id, name, st, en, sc,
  coalesce(get_json_object(i,'$.filepath'), get_json_object(i,'$.file_path'), get_json_object(i,'$.path')) fp,
  get_json_object(i,'$.start_line') sl, get_json_object(i,'$.end_line') el,
  substr(get_json_object(i,'$.old_string'),1,1500) old_s, substr(get_json_object(i,'$.command'),1,1500) cmd,
  get_json_object(o,'$.status') ost,
  substr(coalesce(get_json_object(o,'$.error_message'), get_json_object(o,'$.details.stderr')),1,300) oerr,
  case when get_json_object(i,'$.command') like '%find.py%' then substr(get_json_object(o,'$.stdout'),1,2500)
       when get_json_object(i,'$.command') like '%edit.py%' then substr(get_json_object(o,'$.stdout'),1,400)
       end oout,
  get_json_object(o,'$.exit_code') ec
from t
"""


def spans_sql() -> str:
    """The query that downloads the tool spans ``--spans`` reads (about 9,500 rows, 5 MB)."""
    return SPANS_SQL.format(labels=", ".join(f"'{label}'" for label in LABELS))

# The rules: one per top category, at most two sentences, in the agent prompt's voice. No fixed call number.
RULES: dict[str, str] = {
    "kept_searching_after_right_function": (
        "Once a read shows the lines that produce the behaviour in the issue, your next call edits them: make the "
        "smallest change there before reading callers, base classes or other files. Read on only to fix a test that "
        "fails after that edit, or for another place the issue itself names."
    ),
    "wrong_file": (
        "When `find.py` and one grep of the whole repository cannot find a module, function or class that the issue "
        "names, it does not exist yet and is part of the fix: create it where the issue or the neighbouring package "
        "puts it, instead of searching other folders for it."
    ),
}


# --- the reference side ------------------------------------------------------------------------------------------

def _norm(path: str | None) -> str:
    p = (path or "").strip().strip("'\"")
    for prefix in ("/workspace/", "workspace/"):
        if p.startswith(prefix):
            p = p[len(prefix):]
    p = re.sub(r"^/tmp/swegemma_sandbox_[^/]+/workspace/", "", p)
    while p.startswith("./"):
        p = p[2:]
    return p


def _patch_files(patch: str) -> dict[str, list[tuple[str, int, str]]]:
    """file -> [(kind, base_line, text)]: '-' a removed base line; '+' text inserted after base_line."""
    out: dict[str, list[tuple[str, int, str]]] = {}
    cur = None
    old = 0
    for line in (patch or "").splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(\S+) b/(\S+)", line)
            cur = m.group(2) if m else None
            if cur is not None:
                out.setdefault(cur, [])
            continue
        if line.startswith("+++ "):
            if line.startswith("+++ b/"):
                cur = line[6:].strip()
                out.setdefault(cur, [])
            continue
        if line.startswith("--- "):
            continue
        m = re.match(r"@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", line)
        if m:
            old = int(m.group(1))
            if m.group(2) == "0":          # a pure insertion: git numbers it by the line before
                old += 1
            continue
        if cur is None or not line or line.startswith("\\"):
            continue
        if line[0] == " ":
            old += 1
        elif line[0] == "-":
            out[cur].append(("-", old, line[1:]))
            old += 1
        elif line[0] == "+":
            out[cur].append(("+", old - 1, line[1:]))
    return out


def _defs(source: str):
    """(start, end, col, qualname) of every def and class, and the line spans of import statements."""
    tree = ast.parse(source)
    defs, imports = [], []

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                name = f"{prefix}{child.name}"
                defs.append((start, child.end_lineno, child.col_offset, name, isinstance(child, ast.ClassDef)))
                walk(child, name + ".")
            elif isinstance(child, (ast.Import, ast.ImportFrom)):
                imports.append((child.lineno, child.end_lineno))
            else:
                walk(child, prefix)

    walk(tree, "")
    return defs, imports


def _innermost(defs, line: int, kind: str = "-", text: str = ""):
    """The innermost def/class holding a removed base line, or holding text inserted after that line."""
    best = None
    indent = len(text) - len(text.lstrip()) if text.strip() else None
    for start, end, col, name, is_class in defs:
        inside = start <= line <= end
        if kind == "+" and inside and line == end:
            inside = indent is not None and indent > col      # appended to the body, not after the def
        if inside and (best is None or start >= best[0]):
            best = (start, end, col, name, is_class)
    return best


def _whole(f: str, name: str) -> dict:
    return {"file": f, "name": name, "kind": "file", "start": 1, "end": 10 ** 9, "changed": [1]}


def reference_units(patch: str, base_sources: dict[str, str | None]) -> dict:
    """Files and functions the reference fix changes, tests and import-only changes left out.

    A unit is the innermost def or class around a changed line (a class when the change sits in its body, outside
    any method), or ``<module>`` for top-level code, or the whole file when it is new or not Python.
    """
    files = _patch_files(patch)
    code = [f for f in files if not TEST_PATH.search(f) and f.endswith(".py")]
    if not code:
        code = [f for f in files if not TEST_PATH.search(f) and not f.endswith((".md", ".rst", ".txt"))]
    units, defs_by_file = [], {}
    for f in code:
        src = base_sources.get(f)
        if not f.endswith(".py"):
            units.append(_whole(f, "<file>"))
            continue
        if src is None:
            units.append(_whole(f, "<new file>"))
            continue
        try:
            defs, imports = _defs(src)
        except SyntaxError:
            units.append(_whole(f, "<file>"))
            continue
        defs_by_file[f] = defs
        by_name: dict[str, dict] = {}
        open_import = False                  # inside a parenthesised import the fix adds
        for kind, line, text in files[f]:
            stripped = text.strip()
            if kind == "+" and stripped.startswith(("import ", "from ")) and "(" in stripped and ")" not in stripped:
                open_import = True
                continue
            if open_import and kind == "+":
                open_import = ")" not in stripped
                continue
            open_import = False
            if not stripped:
                continue
            d = _innermost(defs, line, kind, text)
            if d is None:
                in_import = any(a <= line <= b and (kind == "-" or line < b) for a, b in imports)
                if in_import or stripped.startswith(("import ", "from ")):
                    continue
                name, start, end, ukind = "<module>", line, line, "module"
            else:
                start, end, _, name, is_class = d
                ukind = "class" if is_class else "function"
            u = by_name.setdefault(name, {"file": f, "name": name, "kind": ukind, "start": start, "end": end,
                                          "changed": []})
            if ukind == "module":
                u["start"], u["end"] = min(u["start"], line), max(u["end"], line)
            if line not in u["changed"]:
                u["changed"].append(line)
        units.extend(by_name.values())
    for u in units:
        u["changed"].sort()
    return {"files": code, "units": units, "sources": base_sources, "defs": defs_by_file}


def to_workspace(patch: str, base_sources: dict[str, str | None], present: set[str]) -> tuple[str, dict]:
    """An open-navigator fix mapped into its task's workspace (the package root, holding only a few files).

    ``packages/<pkg>/src/`` is dropped from every path, and a file the fix changes is kept only when the workspace
    holds it (``present``: paths the runs listed or read) or the fix creates it. Test files are kept as they are.
    """
    def mapped(path: str) -> str:
        return re.sub(r"^packages/[^/]+/src/", "", path)

    sources = {mapped(f): src for f, src in base_sources.items() if src is None or mapped(f) in present}
    keep = []
    for section in re.split(r"(?m)^(?=diff --git )", patch or ""):
        m = re.match(r"diff --git a/(\S+) b/(\S+)", section)
        if m and (mapped(m.group(2)) in sources or TEST_PATH.search(mapped(m.group(2)))):
            keep.append(re.sub(r"(?m)(a/|b/)packages/[^/ ]+/src/", r"\1", section))
    return "".join(keep), sources


def _locate(source: str, text: str) -> tuple[int, int] | None:
    """Base lines that an edit's old text covers: exact match, else its first distinctive stripped line."""
    if not text or not source:
        return None
    i = source.find(text)
    if i < 0 and text.strip():
        i = source.find(text.strip("\n"))
    if i >= 0:
        start = source.count("\n", 0, i) + 1
        return start, start + text.strip("\n").count("\n")
    lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) > 8]
    base = [ln.strip() for ln in source.splitlines()]
    for ln in lines:
        hits = [n for n, b in enumerate(base, 1) if b == ln]
        if len(hits) == 1:
            return hits[0], hits[0] + len(text.strip("\n").splitlines()) - 1
    return None


def _hits(u: dict, ref: dict, line: int, kind: str = "-", text: str = "") -> bool:
    """Whether a change at base line ``line`` of u's file is in reference unit u."""
    if u["kind"] == "file":
        return True
    if u["kind"] == "module":
        return any(abs(line - c) <= 3 for c in u["changed"])
    d = _innermost(ref["defs"].get(u["file"], []), line, kind, text)
    name = d[3] if d else "<module>"
    if u["kind"] == "function":
        return name == u["name"] or name.startswith(u["name"] + ".")
    return name == u["name"] or (u["start"] <= line <= u["end"] and any(abs(line - c) <= 5 for c in u["changed"]))


def _range_hits(ref: dict, path: str, a: int, b: int) -> bool:
    return any(_hits(u, ref, ln) for u in ref["units"] if u["file"] == path for ln in range(a, b + 1))


def edit_target(path: str, old_text: str, ref: dict) -> str:
    """ref_unit, ref_file_other, ref_file_unknown, other_file or test_file, for one edit."""
    p = _norm(path)
    if TEST_PATH.search(p):
        return "test_file"
    if p not in ref["files"]:
        return "other_file"
    units = [u for u in ref["units"] if u["file"] == p]
    if any(u["kind"] == "file" for u in units):
        return "ref_unit"
    where = _locate((ref.get("sources") or {}).get(p) or "", old_text or "")
    if where is None:
        return "ref_file_unknown"
    return "ref_unit" if _range_hits(ref, p, *where) else "ref_file_other"


def _located_units(ref: dict) -> list[dict]:
    """The units a read can find: functions and classes, or every unit when the fix changes none."""
    units = [u for u in ref["units"] if u["kind"] in ("function", "class")]
    return units or ref["units"]


def read_sees_unit(path: str, start: int, end: int, ref: dict) -> bool:
    """Whether a read of lines start..end of path shows a line the reference fix changes (in a function or class)."""
    p = _norm(path)
    for u in _located_units(ref):
        if u["file"] != p:
            continue
        if u["kind"] == "file":
            return True
        if any(start - READ_WINDOW <= c <= end + READ_WINDOW for c in u["changed"]):
            return True
    return False


def patch_units(patch: str, ref: dict) -> tuple[int, int, int]:
    """(reference units the patch changes, units it leaves alone, non-test files outside the fix it changes)."""
    files = _patch_files(patch)
    hit = set()
    for f, changes in files.items():
        if f not in ref["files"]:
            continue
        for u in ref["units"]:
            if u["file"] == f and any(_hits(u, ref, line, kind, text) for kind, line, text in changes
                                      if text.strip() or kind == "-"):
                hit.add((f, u["name"]))
    new = _new_files(patch)
    other = sum(1 for f, ch in files.items()
                if f not in ref["files"] and f not in new and not TEST_PATH.search(f) and ch)
    return len(hit), len(ref["units"]) - len(hit), other


def _new_files(patch: str) -> set[str]:
    """Files the patch creates: a scratch script left in /workspace, unless the fix itself creates it."""
    out, cur = set(), None
    for line in (patch or "").splitlines():
        m = re.match(r"diff --git a/(\S+) b/(\S+)", line)
        if m:
            cur = m.group(2)
        elif cur and (line.startswith("new file mode") or line == "--- /dev/null"):
            out.add(cur)
    return out


# --- the agent side: one run's tool calls -------------------------------------------------------------------------

_SED = re.compile(r"sed\s+-n\s+['\"]?(\d+)\s*,\s*(\d+)\s*p['\"]?\s+(\S+\.py)")
_CAT = re.compile(r"(?:^|[;&|]\s*|\s)(cat|head|nl)\s+(?:-n\s*(\d+)\s+)?(\S+\.py)")
_EDIT_PY = re.compile(r"/tmp/h/edit\.py\s+(\S+\.py)")
_SED_I = re.compile(r"sed\s+-i\S*\s+(?:-e\s+)?(?:'[^']*'|\"[^\"]*\"|\S+)\s+(\S+\.py)")
_REDIRECT = re.compile(r"(?:cat\s*(?:<<-?\s*'?\w+'?)?\s*>|>)\s*(\S+\.py)")
_FIND_LINE = re.compile(r"^(\S+\.py)\b", re.M)
_LOOK = re.compile(r"^\s*(cd\s+\S+\s*&&\s*)?(grep|egrep|rg|sed\s+-n|cat|head|tail|nl|find|ls|wc|awk|tree|"
                   r"git\s+(log|show|grep|diff|ls-files)|python3?\s+/tmp/h/find\.py(?!\s+--tests))\b")
_DEF_SEARCH = re.compile(r"\b(?:def|class)\s+(\w+)")
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _empty_names(cmd: str, span: dict) -> list[str]:
    """Names a whole-repository search looked for and found nowhere: a recursive grep for ``def X`` or ``class X``
    that matched nothing, or find.py's "No Python file contains" for identifier-like arguments."""
    err = span.get("oerr") or ""
    if "find.py" in cmd and "--tests" not in cmd and err.startswith("No Python file contains"):
        args = re.findall(r"\"([^\"]*)\"|'([^']*)'|(\S+)", cmd.split("find.py", 1)[1])
        words = [a or b or c for a, b, c in args]
        return [w for w in words if _NAME.match(w) and ("_" in w or any(ch.isupper() for ch in w[1:]))]
    if re.match(r"\s*(cd\s+\S+\s*&&\s*)?(grep|egrep|rg)\b", cmd) and span.get("ost") == "error" and not err.strip():
        recursive = cmd.lstrip().startswith("rg") or re.search(r"\s-\w*[rR]", cmd)
        try:
            words = shlex.split(cmd)
        except ValueError:
            words = cmd.split()
        words = words[:words.index("|")] if "|" in words else words
        paths = [w for w in words[1:] if not w.startswith("-") and "/" in w or w.endswith(".py")]
        one_file = bool(paths) and all(w.endswith(".py") for w in paths)
        if recursive and not one_file:
            return _DEF_SEARCH.findall(cmd)
    return []


def _search_block(cmd: str) -> str:
    m = re.search(r"<<<<<<< SEARCH\n(.*?)\n=======", cmd or "", re.S)
    return m.group(1) if m else ""


def tool_events(spans: list[dict], ref: dict, base_exists: dict[str, bool]) -> list[dict]:
    """Paid tool calls in order, each with what it read or edited relative to the reference fix."""
    spans = sorted((s for s in spans if s["name"] in TOOLS), key=lambda s: (int(s["st"]), int(s["en"] or 0)))
    events, n = [], 0
    for s in spans:
        if s["name"] in FREE_TOOLS or "budget exhausted" in (s.get("oerr") or "").lower():
            continue                         # free, or refused after the budget ran out
        n += 1
        ok = s.get("sc") != "STATUS_CODE_ERROR" and s.get("ost") != "error"
        ev = {"num": n, "tool": s["name"], "read_file": False, "read_unit": False, "edit": None, "edit_ok": ok,
              "path": _norm(s.get("fp")), "look": s["name"] == "read_file", "empty_names": [],
              "text": f"{s.get('cmd') or ''} {s.get('fp') or ''}"}
        if s["name"] == "read_file" and ok:
            a = int(s["sl"]) if str(s.get("sl") or "").isdigit() else 1
            b = int(s["el"]) if str(s.get("el") or "").isdigit() else a + READ_LINES - 1
            b = min(b, a + READ_LINES - 1)
            ev["read_file"] = ev["path"] in ref["files"]
            ev["read_unit"] = read_sees_unit(ev["path"], a, b, ref)
        elif s["name"] == "edit_file":
            ev["edit"] = edit_target(ev["path"], s.get("old_s") or "", ref)
        elif s["name"] == "write_file":
            p = ev["path"]
            if p.startswith("/") or "traversal" in (s.get("oerr") or "").lower():
                ev["edit"] = None                                   # a scratch script outside /workspace
            elif p in ref["files"]:
                ev["edit"] = "ref_unit" if any(u["file"] == p and u["kind"] == "file" for u in ref["units"]) \
                    else "ref_file_unknown"
            elif TEST_PATH.search(p):
                ev["edit"] = "test_file"
            elif base_exists.get(p) or base_exists.get(s.get("fp") or ""):
                ev["edit"] = "other_file"
        elif s["name"] == "run_command":
            cmd = s.get("cmd") or ""
            ev["look"] = bool(_LOOK.match(cmd)) and "edit.py" not in cmd and " > " not in cmd
            ev["empty_names"] = _empty_names(cmd, s)
            for m in _SED.finditer(cmd):
                p = _norm(m.group(3))
                ev["read_file"] |= p in ref["files"]
                ev["read_unit"] |= read_sees_unit(p, int(m.group(1)), int(m.group(2)), ref)
            for m in _CAT.finditer(cmd):
                p = _norm(m.group(3))
                if p in ref["files"] and ">" not in cmd.split(m.group(3))[0][-3:]:
                    ev["read_file"] = True
                    ev["read_unit"] |= read_sees_unit(p, 1, int(m.group(2) or 120), ref)
            m = _EDIT_PY.search(cmd)
            if m:
                out = s.get("oout") or ""
                ev["path"] = _norm(m.group(1))
                ev["edit"] = edit_target(ev["path"], _search_block(cmd), ref)
                ev["edit_ok"] = ok and "NOTHING WRITTEN" not in out and str(s.get("ec") or "0") in ("0", "None")
                if ev["edit"] == "ref_file_unknown":
                    lm = re.search(r"matched lines (\d+)-(\d+)", out)
                    if lm and _range_hits(ref, ev["path"], int(lm.group(1)), int(lm.group(2))):
                        ev["edit"] = "ref_unit"
            else:
                m = _SED_I.search(cmd) or _REDIRECT.search(cmd)
                if m and not m.group(1).startswith("/tmp"):
                    p = _norm(m.group(1))
                    if p in ref["files"]:
                        ev["path"], ev["edit"] = p, "ref_file_unknown"
                    elif not TEST_PATH.search(p) and base_exists.get(p):
                        ev["path"], ev["edit"] = p, "other_file"
            if "find.py" in cmd and "--tests" not in cmd and s.get("oout"):
                ev["find_files"] = [_norm(x) for x in _FIND_LINE.findall(s["oout"])]
        events.append(ev)
    return events


def run_features(events: list[dict], ref: dict, final_patch: str) -> dict:
    """The runs-table columns that come from one run's calls and final patch."""
    def first(pred):
        return next((e["num"] for e in events if pred(e)), None)

    fix_edits = [e for e in events if e["edit"] in ("ref_unit", "ref_file_other", "ref_file_unknown", "other_file")]
    ref_edits = [e for e in fix_edits if e["edit"] != "other_file"]
    hit, missed, other = patch_units(final_patch, ref)
    find = next((e["find_files"] for e in events if e.get("find_files") is not None), None)
    rank = None
    if find is not None:
        ranks = [i for i, f in enumerate(find, 1) if f in ref["files"]]
        rank = ranks[0] if ranks else 99
    t_unit = first(lambda e: e["read_unit"] or (e["edit"] == "ref_unit" and e["edit_ok"]))
    t_edit = first(lambda e: e in fix_edits and e["edit_ok"])
    end = t_edit if t_edit else len(events) + 1
    last_ref = ref_edits[-1] if ref_edits else None
    keys = []
    for u in ref["units"]:
        if u["name"] == "<new file>":
            parts = u["file"][:-3].split("/") if u["file"].endswith(".py") else u["file"].split("/")
            stem = parts[-1]
            keys += [stem] if ("_" in stem and len(stem) >= 6) else ["/".join(parts[-2:]), ".".join(parts[-2:])]
    new_lib = [f for f in _new_files(final_patch) if not TEST_PATH.search(f)]
    defined = set(re.findall(r"^\+\s*(?:async\s+)?(?:def|class)\s+(\w+)", final_patch or "", re.M))
    missing = {n for e in events if e["num"] < end for n in e.get("empty_names", []) if n not in defined}
    return {
        "call_count": len(events),
        "ref_file_count": len(ref["files"]),
        "ref_unit_count": len(ref["units"]),
        "ref_new_file_count": sum(u["name"] == "<new file>" for u in ref["units"]),
        "ref_files": ";".join(ref["files"]),
        "ref_units": ";".join(f"{u['file']}::{u['name']}" for u in ref["units"]),
        "find_rank_num": rank,
        "first_ref_file_read_num": first(lambda e: e["read_file"] or e["read_unit"]),
        "first_ref_unit_read_num": t_unit,
        "first_edit_num": t_edit,
        "first_edit_attempt_num": first(lambda e: e in fix_edits),
        "first_ref_edit_num": first(lambda e: e in ref_edits and e["edit_ok"]),
        "first_ref_unit_edit_num": first(lambda e: e["edit"] == "ref_unit" and e["edit_ok"]),
        "first_other_edit_num": first(lambda e: e["edit"] == "other_file" and e["edit_ok"]),
        "edit_attempt_count": len(fix_edits),
        "edit_fail_count": sum(not e["edit_ok"] for e in fix_edits),
        "ref_edit_fail_count": sum(not e["edit_ok"] for e in ref_edits),
        "is_last_ref_edit_failed": bool(last_ref and not last_ref["edit_ok"]),
        "is_patch_empty": not (final_patch or "").strip(),
        "is_patch_ref_file": any(f in ref["files"] and ch for f, ch in _patch_files(final_patch).items()),
        "patch_units_hit": hit,
        "patch_units_missed": missed,
        "patch_other_file_count": other,
        "reads_after_unit_count": (end - t_unit - 1) if t_unit and t_unit < end else 0,
        "unit_read_count": sum(e["read_unit"] for e in events),
        "looks_after_unit_count": sum(e["look"] for e in events if t_unit and t_unit < e["num"] < end),
        "is_new_name_searched": any(k in e["text"] for k in keys for e in events),
        "missing_name_count": len(missing),
        "missing_names": ";".join(sorted(missing)),
        "patch_new_file_count": len(new_lib),
    }


RUN_COLUMNS = [
    "run_label", "instance_id", "is_resolved", "is_passable", "ended_code", "call_count", "ref_file_count",
    "ref_unit_count", "ref_new_file_count", "ref_files", "ref_units", "find_rank_num", "first_ref_file_read_num", "first_ref_unit_read_num",
    "first_edit_num", "first_edit_attempt_num", "first_ref_edit_num", "first_ref_unit_edit_num", "first_other_edit_num", "edit_attempt_count",
    "edit_fail_count", "ref_edit_fail_count", "is_last_ref_edit_failed", "is_patch_empty", "is_patch_ref_file",
    "patch_units_hit", "patch_units_missed", "patch_other_file_count", "reads_after_unit_count", "unit_read_count",
    "looks_after_unit_count", "is_new_name_searched", "missing_name_count", "missing_names", "patch_new_file_count",
]


def build(spans_path: Path, meta_path: Path, refs_path: Path, patches_path: Path, passable: set[str]) -> list[dict]:
    meta = [json.loads(x) for x in spans_lines(meta_path)]
    by_trace: dict[str, list[dict]] = defaultdict(list)
    for x in spans_lines(spans_path):
        s = json.loads(x)
        by_trace[s["trace_id"]].append(s)
    refs = {}
    for x in spans_lines(refs_path):
        r = json.loads(x)
        ref = reference_units(r["patch"], r["base_sources"])
        refs[r["instance_id"]] = (ref, r.get("base_exists") or {})
    patches = {(p["run_label"], p["instance_id"]): p["patch"] for p in map(json.loads, spans_lines(patches_path))}
    rows = []
    for m in sorted(meta, key=lambda m: (LABELS.index(m["run_label"]), m["instance_id"])):
        ref, exists = refs[m["instance_id"]]
        events = tool_events(by_trace[m["trace_id"]], ref, exists)
        row = {"run_label": m["run_label"], "instance_id": m["instance_id"],
               "is_resolved": m["is_resolved"] == "true",
               "is_passable": m["instance_id"] in passable or not m["run_label"].startswith("devset-"),
               "ended_code": m["ended_code"]}
        row.update(run_features(events, ref, patches[(m["run_label"], m["instance_id"])]))
        rows.append(row)
    return rows


def spans_lines(path: Path):
    with Path(path).open() as fh:
        for line in fh:
            if line.strip():
                yield line


# --- the classifier --------------------------------------------------------------------------------------------

def _num(v):
    if v in (None, "", "None"):
        return None
    return int(float(v))


def _bool(v) -> bool:
    return v is True or str(v).lower() == "true"


def _row(run: dict) -> dict:
    r = dict(run)
    for k in RUN_COLUMNS:
        if k.endswith(("_num", "_count", "_hit", "_missed")):
            r[k] = _num(r.get(k))
        elif k.startswith("is_"):
            r[k] = _bool(r.get(k))
    for k in ("call_count", "ref_file_count", "ref_unit_count", "ref_new_file_count", "edit_attempt_count", "edit_fail_count", "ref_edit_fail_count",
              "patch_units_hit", "patch_units_missed", "patch_other_file_count", "reads_after_unit_count",
              "unit_read_count", "looks_after_unit_count", "missing_name_count", "patch_new_file_count"):
        r[k] = r.get(k) or 0
    return r


def classify(run: dict) -> tuple[str, str]:
    """(category_code, evidence_text): the first decision that made success unlikely, for one failed run.

    Read in the run's order, and only decisions the run never undid: the place it edited (file, then function),
    when it started editing, whether its edits landed, and whether the patch reached every place the fix changes.
    """
    r = _row(run)
    if r["is_resolved"]:
        raise ValueError("a solved run has no first wrong decision")
    n = r["call_count"]
    half = n / 2
    capped = r["ended_code"] in CAPPED
    # with no library change, a run that ended itself near the end of the budget gave up under the budget warning
    out_of_budget = capped or (r["ended_code"] == "ended_itself" and n >= NEAR_CAP_CALLS)
    ref_files = r.get("ref_files") or "?"
    t_file, t_unit, t_edit = r["first_ref_file_read_num"], r["first_ref_unit_read_num"], r["first_edit_num"]
    seen = f"first read of a fix file at call {t_file}" if t_file else "never read a fix file"
    seen_u = f"first saw a line the fix changes at call {t_unit}" if t_unit else "never saw a line the fix changes"
    rank = r.get("find_rank_num")
    find = "" if rank is None else (f"; find.py listed the fix file {'not at all' if rank == 99 else f'at rank {rank}'}")

    t_try = r.get("first_edit_attempt_num") or t_edit
    if r["is_patch_empty"] or not (r["is_patch_ref_file"] or r["patch_other_file_count"]):
        if out_of_budget and t_try and t_try > half and (t_file or r["first_ref_edit_num"]):
            if t_unit and t_unit <= half:
                return ("kept_searching_after_right_function",
                        f"no library change; {seen_u}, first edit tried at call {t_try} of {n} ({r['ended_code']})")
            return "edit_too_late", f"no library change; first edit tried at call {t_try} of {n} ({r['ended_code']}); {seen_u}"
        if r["edit_attempt_count"] and r["edit_fail_count"] == r["edit_attempt_count"] and r["ref_edit_fail_count"]:
            return ("edit_failed_unrecovered",
                    f"no library change; all {r['edit_attempt_count']} edits to the fix file failed, the first at call {t_try} "
                    f"({r['ended_code']}, {n} calls)")
        if not t_file and not r["first_ref_edit_num"]:
            if r.get("ref_new_file_count") and r["ref_new_file_count"] == r["ref_file_count"]:
                return ("wrong_file", f"no library change; the fix creates {ref_files}, which the run never created "
                                      f"({r['ended_code']}, {n} calls)")
            return "wrong_file", f"no library change; never read {ref_files} ({r['ended_code']}, {n} calls){find}"
        if not t_unit:
            return ("right_file_wrong_function",
                    f"no library change; {seen} but never the lines the fix changes ({r['ended_code']}, {n} calls)")
        if out_of_budget and t_unit <= half:
            return ("kept_searching_after_right_function",
                    f"no library change; {seen_u}, then {r['reads_after_unit_count']} more calls without a lasting edit "
                    f"({r['ended_code']}, {n} calls)")
        if out_of_budget:
            return "edit_too_late", f"no library change; {seen_u} of {n} ({r['ended_code']}), no lasting edit after it"
        return "other", f"no library change; {seen_u}, ended itself after {n} calls without editing"

    if not r["is_patch_ref_file"]:
        return ("wrong_file", f"patch changes {r['patch_other_file_count']} other file(s), none of {ref_files}; "
                              f"{seen}{find}")
    if not r["patch_units_hit"]:
        return ("right_file_wrong_function",
                f"patch is in {ref_files} but none of the {r['ref_unit_count']} function(s) the fix changes; {seen_u}")
    if capped and t_try and t_try > half:
        t_edit = t_try
        if t_unit and t_unit <= half:
            return ("kept_searching_after_right_function",
                    f"{seen_u}, first edit at call {t_edit} of {n} ({r['ended_code']}); patch reaches "
                    f"{r['patch_units_hit']} of {r['ref_unit_count']} fix function(s)")
        return ("edit_too_late", f"first edit at call {t_edit} of {n} ({r['ended_code']}); {seen_u}; patch reaches "
                                 f"{r['patch_units_hit']} of {r['ref_unit_count']} fix function(s)")
    if r["is_last_ref_edit_failed"]:
        return ("edit_failed_unrecovered",
                f"last edit to the fix file failed and was not redone ({r['ref_edit_fail_count']} failed of "
                f"{r['edit_attempt_count']}); patch reaches {r['patch_units_hit']} of {r['ref_unit_count']}")
    if r["patch_units_missed"]:
        units = (r.get("ref_units") or "").split(";")
        shown = ";".join(units[:4]) + (f" and {len(units) - 4} more" if len(units) > 4 else "")
        return ("incomplete_multi_place_patch",
                f"patch reaches {r['patch_units_hit']} of {r['ref_unit_count']} fix functions ({shown})")
    return "other", f"patch reaches all {r['ref_unit_count']} fix function(s) and still fails (the change is wrong)"


# --- the rules: mechanism and harm ------------------------------------------------------------------------------

def rule_changes(run: dict, category_code: str) -> bool:
    """Whether following the rule for category_code would plausibly have changed this failure's first wrong decision.

    Strict: the failure is in that category, its task can pass, and the run shows the rule's trigger.
    - kept searching: after first seeing a line the fix changes the run made at least ``MIN_LOOKS`` more reads or
      searches before any lasting edit, and it showed it knew the place (it read those lines again, or edited a
      fix function later).
    - wrong file: the fix creates every file it changes (a module the tests import), the run searched for that
      module's name, and it never created a library file of its own.
    """
    r = _row(run)
    if r["is_resolved"] or not r["is_passable"] or category_code not in RULES:
        return False
    if classify(run)[0] != category_code:
        return False
    if category_code == "kept_searching_after_right_function":
        return r["looks_after_unit_count"] >= MIN_LOOKS and (
            r["unit_read_count"] >= 2 or r["first_ref_unit_edit_num"] is not None)
    if category_code == "wrong_file":
        return (0 < r["ref_new_file_count"] == r["ref_file_count"] and r["is_new_name_searched"]
                and not r["patch_new_file_count"])
    return False


def rule_interrupts(run: dict, category_code: str) -> bool:
    """Whether the rule for category_code would have interrupted the path that solved this run.

    - kept searching: the solved run first saw a line the fix changes and then made at least ``MIN_LOOKS`` more
      reads or searches before its first edit; the rule would have cut them.
    - wrong file: before its first edit the solved run searched the whole repository for a def or class, or ran
      find.py on an identifier, and found nothing, for a name its patch never defines; the rule would have had it
      create that name.
    """
    r = _row(run)
    if not r["is_resolved"]:
        return False
    if category_code == "kept_searching_after_right_function":
        return bool(r["first_ref_unit_read_num"]) and r["looks_after_unit_count"] >= MIN_LOOKS
    if category_code == "wrong_file":
        return r["missing_name_count"] > 0
    return False


def accepted(changed: int, interrupted: int) -> bool:
    return changed >= MIN_CHANGED and interrupted <= MAX_INTERRUPTED


# --- command line ------------------------------------------------------------------------------------------------

def read_runs(path: Path = RUNS_PATH) -> list[dict]:
    with Path(path).open() as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with Path(path).open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in columns})


def report(runs: list[dict]) -> tuple[list[dict], dict]:
    out = []
    for run in runs:
        r = _row(run)
        if r["is_resolved"]:
            continue
        code, ev = classify(run)
        out.append({"run_label": r["run_label"], "instance_id": r["instance_id"], "category_code": code,
                    "evidence_text": ev, "is_passable": r["is_passable"]})
    checks = {}
    for code in RULES:
        changed = [_row(x) for x in runs if not _bool(x["is_resolved"]) and rule_changes(x, code)]
        hurt = [_row(x) for x in runs if _bool(x["is_resolved"]) and rule_interrupts(x, code)]
        checks[code] = {"changed": changed, "interrupted": hurt, "accepted": accepted(len(changed), len(hurt))}
    return out, checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--spans", type=Path)
    ap.add_argument("--meta", type=Path)
    ap.add_argument("--refs", type=Path)
    ap.add_argument("--patches", type=Path)
    ap.add_argument("--passable", type=Path, help="one practice task id per line")
    args = ap.parse_args(argv)
    if args.build:
        passable = set(Path(args.passable).read_text().split()) if args.passable else set()
        write_csv(RUNS_PATH, build(args.spans, args.meta, args.refs, args.patches, passable), RUN_COLUMNS)
    runs = read_runs()
    rows, checks = report(runs)
    write_csv(OUT_PATH, rows, ["run_label", "instance_id", "category_code", "evidence_text", "is_passable"])
    print(f"{len(runs)} runs, {sum(_bool(r['is_resolved']) for r in runs)} solved, {len(rows)} failed")
    cats = Counter(r["category_code"] for r in rows)
    passable = Counter(r["category_code"] for r in rows if _bool(r["is_passable"]))
    print(f"\n{'category':40s} {'failed':>6s} {'passable':>8s}")
    for c in CATEGORIES:
        print(f"{c:40s} {cats[c]:6d} {passable[c]:8d}")
    print("\nby run label")
    print(f"{'':22s}" + "".join(f"{c[:10]:>11s}" for c in CATEGORIES))
    for lab in LABELS:
        cl = Counter(r["category_code"] for r in rows if r["run_label"] == lab)
        print(f"{lab:22s}" + "".join(f"{cl[c]:11d}" for c in CATEGORIES))
    for code, ch in checks.items():
        print(f"\nrule for {code}: changes {len(ch['changed'])} failures, interrupts {len(ch['interrupted'])} solved "
              f"runs -> {'accept' if ch['accepted'] else 'reject'}")
        print("  changed:", ", ".join(f"{r['instance_id']} ({r['run_label']})" for r in ch["changed"]))
        print("  interrupted:", ", ".join(f"{r['instance_id']} ({r['run_label']})" for r in ch["interrupted"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
