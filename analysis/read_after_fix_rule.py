"""Rule version 2 for kept-searching runs: N reads after the fix location, checked by mechanism and harm (#129).

CPU estimate from recorded runs, not a run of the change. Finding 20 (``analysis/first_wrong_decision.py``, #125)
found that the most common first wrong decision in the 216 failed of 294 31B runs is to keep reading after the lines
the fix changes are on screen (56 runs), and that its rule "your next call edits them" would interrupt 39 solved runs.
The clue it left: 10 or more reads after the fix lines were first on screen, in 48 of the 56 failures against 7 of the
77 solved runs that saw them. This script turns that clue into a trigger the agent can count, three ways (``PROXIES``):

- ``fix_lines``: reads after the first read that showed a line the reference fix changes. This is finding 20's
  measure; the reference fix stands in for "the lines that produce the behaviour", which the agent judges for itself.
- ``own_edit_lines``: reads after the first read that showed code the run later tries to edit. A run that never tries
  an edit falls back to ``fix_lines`` (its stand-in).
- ``edit_file_open``: reads after the first read of the file the run first tries to edit (a run that never tries one:
  of a file the fix changes), and the count restarts at each successful edit ("since its last edit").

A read is a ``read_file`` call or a read-only command (grep, cat, sed -n, head, find, ls, git show, find.py ...):
``first_wrong_decision.tool_events``' ``look``. The rule fires at the N-th read with no library edit since the anchor,
and then the agent's next call must be an edit. For N in ``READ_COUNTS``:

- changed failure: a ``kept_searching_after_right_function`` failure where the rule fires and the run still made
  another call before its first lasting edit (before it ended, when it never made one);
- interrupted solved run: a solved run where the rule fires and the run still made another call before its first
  edit that is part of its solving patch (a library file the final patch changes). A solved run with no such edit
  (its empty patch passes) cannot be interrupted and is left out.

A trigger is kept when it changes at least ``MIN_CHANGED`` failures and interrupts at most ``MAX_INTERRUPTED`` solved
runs at some N (ADR 0004). The reference fix is used only to measure.

    python analysis/read_after_fix_rule.py      # read analysis/read_after_fix_rule_runs.csv, write the table, print
    python analysis/read_after_fix_rule.py --build --spans S --meta M --refs R --patches P --turns T [--passable F]

``--build`` reads the same downloads as ``first_wrong_decision.py --build`` (they stay out of the repository) plus
``--turns``: one JSON line per trace (trace_id, n, sec), the model turns' count and seconds, from ``turns_sql()``.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS_PATH = ROOT / "analysis" / "read_after_fix_rule_runs.csv"
OUT_PATH = ROOT / "analysis" / "read_after_fix_rule.csv"

_spec = importlib.util.spec_from_file_location("first_wrong_decision", ROOT / "analysis" / "first_wrong_decision.py")
fwd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fwd)

PROXIES = ("fix_lines", "own_edit_lines", "edit_file_open")
READ_COUNTS = (6, 8, 10, 12)
RESTARTS = {"fix_lines": False, "own_edit_lines": False, "edit_file_open": True}
KEPT = "kept_searching_after_right_function"
LIBRARY = ("ref_unit", "ref_file_other", "ref_file_unknown", "other_file")
MIN_CHANGED = fwd.MIN_CHANGED
MAX_INTERRUPTED = fwd.MAX_INTERRUPTED

# Rule version 2, in the agent prompt's voice: at most two sentences, a count of reads, no call number.
RULE_TEXT = (
    "Count every read or search (read_file, cat, sed -n, grep, find.py) from the first one that showed the lines you "
    "plan to change; once that count reaches 12 without an edit, stop and make the smallest change to those lines. "
    "After that, read again only to fix a test that fails or to reach another place the issue itself names."
)

TURNS_SQL = """
with m as (select trace_id from coding_agent_trace_metadata where tags['run_label'] in ({labels}))
select s.trace_id, count(*) n, sum((s.end_time_unix_nano - s.start_time_unix_nano) / 1e9) sec
from coding_agent_otel_spans s inner join m on s.trace_id = m.trace_id
where s.name = 'model turn'
group by s.trace_id
"""

RUN_COLUMNS = [
    "run_label", "instance_id", "is_resolved", "is_passable", "category_code", "call_count", "call_codes_text",
    "decision_call_num", "fix_lines_anchor_num", "own_edit_lines_anchor_num", "own_edit_anchor_source_code",
    "edit_file_open_anchor_num", "turn_count", "turn_seconds",
]
OUT_COLUMNS = [
    "proxy_code", "trigger_read_count", "changed_failure_count", "changed_passable_count", "interrupted_solved_count",
    "other_failed_fired_count", "is_accepted", "avg_cut_read_count", "avg_cut_seconds", "p50_fire_call_num",
    "interrupted_runs_text",
]


def turns_sql() -> str:
    """The query that downloads ``--turns`` (one row per trace: model turns and their seconds)."""
    return TURNS_SQL.format(labels=", ".join(f"'{label}'" for label in fwd.LABELS))


# --- one call: what it shows, where an edit lands, its letter --------------------------------------------------

def shown_ranges(span: dict) -> list[tuple[str, int, int]]:
    """The (path, first line, last line) ranges a read puts on screen: read_file, sed -n, cat or head on a file.

    A read_file returns at most 150 lines; a cat counts as its first 120, as in ``first_wrong_decision``. A grep shows
    matching lines, not a range, and is not counted here.
    """
    out = []
    ok = span.get("sc") != "STATUS_CODE_ERROR" and span.get("ost") != "error"
    if span.get("name") == "read_file" and ok:
        a = int(span["sl"]) if str(span.get("sl") or "").isdigit() else 1
        b = int(span["el"]) if str(span.get("el") or "").isdigit() else a + fwd.READ_LINES - 1
        out.append((fwd._norm(span.get("fp")), a, min(b, a + fwd.READ_LINES - 1)))
    elif span.get("name") == "run_command" and ok:
        cmd = span.get("cmd") or ""
        for m in fwd._SED.finditer(cmd):
            out.append((fwd._norm(m.group(3)), int(m.group(1)), int(m.group(2))))
        for m in fwd._CAT.finditer(cmd):
            if ">" not in cmd.split(m.group(3))[0][-3:]:
                out.append((fwd._norm(m.group(3)), 1, int(m.group(2) or 120)))
    return out


def _unescape(text: str) -> str:
    return text.replace("\\n", "\n").replace('\\"', '"').replace("\\t", "\t")


def edit_location(span: dict, path: str, sources: dict) -> tuple[str, int | None, int | None]:
    """(path, first line, last line) of the base source that an edit's old text covers, or (path, None, None).

    edit_file: its old_string (some calls send a literal backslash-n, tried unescaped); edit.py: the "matched lines"
    it printed, else its SEARCH block. The file level is kept when the file's base source is not at hand (the fix does
    not change it), the call carried no old text, or the edit wrote the file whole (write_file, sed -i, a redirect).
    """
    text = ""
    if span.get("name") == "edit_file":
        text = span.get("old_s") or ""
    elif span.get("name") == "run_command" and "edit.py" in (span.get("cmd") or ""):
        m = re.search(r"matched lines (\d+)-(\d+)", span.get("oout") or "")
        if m:
            return path, int(m.group(1)), int(m.group(2))
        text = fwd._search_block(span.get("cmd") or "")
    source = (sources or {}).get(path)
    if source and text:
        where = fwd._locate(source, text) or fwd._locate(source, _unescape(text))
        if where:
            return path, where[0], where[1]
    return path, None, None


def call_codes(events: list[dict]) -> str:
    """One letter per paid call: R read, E successful library edit, T successful edit of another workspace file
    (a test), A failed edit, O anything else (a test run, a script, a scratch file)."""
    out = []
    for e in events:
        if e.get("edit") in LIBRARY and e.get("edit_ok"):
            out.append("E")
        elif e.get("edit") is not None and e.get("edit_ok"):
            out.append("T")
        elif e.get("edit") is not None:
            out.append("A")
        elif e.get("look"):
            out.append("R")
        else:
            out.append("O")
    return "".join(out)


# --- the trigger -----------------------------------------------------------------------------------------------

def fire_call(codes: str, anchor_num: int | None, n: int, stop_num: int | None, restart_on_edit: bool) -> int | None:
    """The call at which the N-th read after the anchor falls, before ``stop_num``; None when it never does.

    Without restart the rule is spent at the first library edit (E). With restart ("since its last edit") any
    successful edit (E or T) sets the count back to zero. A failed edit (A) and other calls (O) neither count nor reset.
    """
    if not anchor_num:
        return None
    stop = stop_num if stop_num else len(codes) + 1
    count = 0
    for num in range(anchor_num + 1, min(stop, len(codes) + 1)):
        code = codes[num - 1]
        if restart_on_edit and code in ("E", "T"):
            count = 0
        elif code == "E":
            return None
        elif code == "R":
            count += 1
            if count == n:
                return num
    return None


def _num(value) -> int | None:
    if value in (None, "", "None"):
        return None
    return int(float(value))


def _true(value) -> bool:
    return value is True or str(value).lower() == "true"


def _fire(run: dict, proxy_code: str, n: int) -> tuple[int | None, int]:
    """(firing call, the call before which a firing must leave a call to cut)."""
    codes = run["call_codes_text"]
    stop = _num(run.get("decision_call_num")) or len(codes) + 1
    fired = fire_call(codes, _num(run.get(f"{proxy_code}_anchor_num")), n, stop, RESTARTS[proxy_code])
    return fired, stop


def _cuts(run: dict, proxy_code: str, n: int) -> bool:
    fired, stop = _fire(run, proxy_code, n)
    return fired is not None and fired + 1 < stop


def changes_failure(run: dict, proxy_code: str, n: int) -> bool:
    """A kept-searching failure where the rule fires with a call still to come before its first lasting edit or end."""
    return not _true(run["is_resolved"]) and run.get("category_code") == KEPT and _cuts(run, proxy_code, n)


def interrupts_solved(run: dict, proxy_code: str, n: int) -> bool:
    """A solved run where the rule fires with a call still to come before its first edit in the solving patch."""
    return _true(run["is_resolved"]) and _num(run.get("decision_call_num")) is not None and _cuts(run, proxy_code, n)


def _fires_elsewhere(run: dict, proxy_code: str, n: int) -> bool:
    return not _true(run["is_resolved"]) and run.get("category_code") != KEPT and _cuts(run, proxy_code, n)


def _cut_reads(run: dict, proxy_code: str, n: int) -> int:
    """Reads between the firing call and the run's first lasting edit or end: an upper bound on what the rule cuts."""
    fired, stop = _fire(run, proxy_code, n)
    return run["call_codes_text"][fired:stop - 1].count("R")


def _names(runs: list[dict]) -> str:
    counts = Counter(f"{r['instance_id']} ({r['run_label']})" for r in runs)
    return "; ".join(f"{k} x{v}" if v > 1 else k for k, v in sorted(counts.items()))


def fire_table(runs: list[dict]) -> list[dict]:
    """One row per proxy and N: changed failures, interrupted solved runs, the pass mark, and the reads cut."""
    failed = [r for r in runs if not _true(r["is_resolved"])]
    turns = sum(_num(r.get("turn_count")) or 0 for r in failed)
    seconds = sum(float(r.get("turn_seconds") or 0) for r in failed)
    per_turn = seconds / turns if turns else 0.0
    rows = []
    for proxy in PROXIES:
        for n in READ_COUNTS:
            changed = [r for r in runs if changes_failure(r, proxy, n)]
            hurt = [r for r in runs if interrupts_solved(r, proxy, n)]
            cut = [_cut_reads(r, proxy, n) for r in changed]
            fired = [_fire(r, proxy, n)[0] for r in changed]
            mean = sum(cut) / len(cut) if cut else None
            rows.append({
                "proxy_code": proxy,
                "trigger_read_count": n,
                "changed_failure_count": len(changed),
                "changed_passable_count": sum(_true(r["is_passable"]) for r in changed),
                "interrupted_solved_count": len(hurt),
                "other_failed_fired_count": sum(_fires_elsewhere(r, proxy, n) for r in runs),
                "is_accepted": len(changed) >= MIN_CHANGED and len(hurt) <= MAX_INTERRUPTED,
                "avg_cut_read_count": round(mean, 1) if cut else "",
                "avg_cut_seconds": round(mean * per_turn, 1) if cut else "",
                "p50_fire_call_num": statistics.median_low(fired) if fired else "",
                "interrupted_runs_text": _names(hurt),
            })
    return rows


# --- building the runs table from the downloads ----------------------------------------------------------------

def _paid_spans(spans: list[dict]) -> list[dict]:
    """The spans ``first_wrong_decision.tool_events`` turns into paid calls, in the same order."""
    spans = sorted((s for s in spans if s["name"] in fwd.TOOLS), key=lambda s: (int(s["st"]), int(s["en"] or 0)))
    return [s for s in spans
            if not (s["name"] in fwd.FREE_TOOLS or "budget exhausted" in (s.get("oerr") or "").lower())]


def _covers(ranges: list[tuple[str, int, int]], where: tuple[str, int | None, int | None]) -> bool:
    path, a, b = where
    return any(p == path and (a is None or (x - fwd.READ_WINDOW <= b and a <= y + fwd.READ_WINDOW))
               for p, x, y in ranges)


def run_row(spans: list[dict], ref: dict, base_exists: dict, final_patch: str, resolved: bool) -> dict:
    """The runs-table columns that come from one run's calls (category, labels and turns are added by ``build``)."""
    paid = _paid_spans(spans)
    events = fwd.tool_events(spans, ref, base_exists)
    assert len(paid) == len(events)
    feats = fwd.run_features(events, ref, final_patch)
    shown = [shown_ranges(s) for s in paid]
    attempts = [(e["num"], edit_location(s, e["path"], ref.get("sources") or {}))
                for s, e in zip(paid, events) if e["edit"] in LIBRARY]
    if resolved:
        files = {f for f in fwd._patch_files(final_patch) if not fwd.TEST_PATH.search(f)}
        ok = [e for e in events if e["edit"] in LIBRARY and e["edit_ok"]]
        decision = next((e["num"] for e in ok if e["path"] in files), None)
    else:
        decision = feats["first_edit_num"]
    if attempts:
        own, source = None, "none"
        for e, ranges in zip(events, shown):
            hit = [w for num, w in attempts if num > e["num"] and _covers(ranges, w)]
            if hit:
                own, source = e["num"], "lines" if any(w[1] is not None for w in hit) else "file"
                break
        first_num, (first_file, _, _) = attempts[0]
        opened = next((e["num"] for e, ranges in zip(events, shown)
                       if e["num"] < first_num and any(p == first_file for p, _, _ in ranges)), None)
    else:
        own, source = feats["first_ref_unit_read_num"], "fix_stand_in"
        opened = feats["first_ref_file_read_num"]
    return {
        "call_count": len(events),
        "call_codes_text": call_codes(events),
        "decision_call_num": decision,
        "fix_lines_anchor_num": feats["first_ref_unit_read_num"],
        "own_edit_lines_anchor_num": own,
        "own_edit_anchor_source_code": source,
        "edit_file_open_anchor_num": opened,
        "_fwd": feats,
    }


def build(spans_path: Path, meta_path: Path, refs_path: Path, patches_path: Path, turns_path: Path,
          passable: set[str]) -> list[dict]:
    meta = [json.loads(x) for x in fwd.spans_lines(meta_path)]
    by_trace: dict[str, list[dict]] = defaultdict(list)
    for x in fwd.spans_lines(spans_path):
        s = json.loads(x)
        by_trace[s["trace_id"]].append(s)
    refs = {}
    for x in fwd.spans_lines(refs_path):
        r = json.loads(x)
        refs[r["instance_id"]] = (fwd.reference_units(r["patch"], r["base_sources"]), r.get("base_exists") or {})
    patches = {(p["run_label"], p["instance_id"]): p["patch"] for p in map(json.loads, fwd.spans_lines(patches_path))}
    turns = {t["trace_id"]: t for t in map(json.loads, fwd.spans_lines(turns_path))}
    rows = []
    for m in sorted(meta, key=lambda m: (fwd.LABELS.index(m["run_label"]), m["instance_id"])):
        ref, exists = refs[m["instance_id"]]
        resolved = m["is_resolved"] == "true"
        patch = patches[(m["run_label"], m["instance_id"])]
        got = run_row(by_trace[m["trace_id"]], ref, exists, patch, resolved)
        base = {"run_label": m["run_label"], "instance_id": m["instance_id"], "is_resolved": resolved,
                "is_passable": m["instance_id"] in passable or not m["run_label"].startswith("devset-"),
                "ended_code": m["ended_code"]}
        feats = got.pop("_fwd")
        category = "" if resolved else fwd.classify({**base, **feats})[0]
        turn = turns.get(m["trace_id"], {})
        rows.append({**base, "category_code": category, **got, "turn_count": turn.get("n", ""),
                     "turn_seconds": round(float(turn["sec"]), 3) if turn.get("sec") else ""})
    return rows


# --- command line ------------------------------------------------------------------------------------------------

def read_csv(path: Path) -> list[dict]:
    with Path(path).open(newline="") as fh:
        return list(csv.DictReader(fh))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--spans", type=Path)
    ap.add_argument("--meta", type=Path)
    ap.add_argument("--refs", type=Path)
    ap.add_argument("--patches", type=Path)
    ap.add_argument("--turns", type=Path)
    ap.add_argument("--passable", type=Path, help="one practice task id per line")
    args = ap.parse_args(argv)
    if args.build:
        passable = set(Path(args.passable).read_text().split()) if args.passable else set()
        rows = build(args.spans, args.meta, args.refs, args.patches, args.turns, passable)
        fwd.write_csv(RUNS_PATH, rows, RUN_COLUMNS)
    runs = read_csv(RUNS_PATH)
    table = fire_table(runs)
    fwd.write_csv(OUT_PATH, table, OUT_COLUMNS)
    failed = [r for r in runs if not _true(r["is_resolved"])]
    kept = [r for r in failed if r["category_code"] == KEPT]
    solved = [r for r in runs if _true(r["is_resolved"])]
    empty = [r for r in solved if _num(r["decision_call_num"]) is None]
    turns = sum(_num(r["turn_count"]) or 0 for r in failed)
    secs = sum(float(r["turn_seconds"] or 0) for r in failed)
    print(f"{len(runs)} runs: {len(solved)} solved ({len(empty)} with no solving edit, left out of harm), "
          f"{len(failed)} failed, {len(kept)} kept searching; mean model turn in failed runs "
          f"{secs / turns:.2f} s ({turns} turns)")
    print(Counter(r["own_edit_anchor_source_code"] for r in runs if r in kept or r in solved))
    print(f"\n{'proxy':16s} {'N':>3s} {'changed':>8s} {'passable':>8s} {'interrupt':>9s} {'other':>6s} "
          f"{'cut reads':>9s} {'cut s':>6s} {'p50 fire':>8s}  verdict")
    for t in table:
        print(f"{t['proxy_code']:16s} {t['trigger_read_count']:3d} {t['changed_failure_count']:8d} "
              f"{t['changed_passable_count']:8d} {t['interrupted_solved_count']:9d} "
              f"{t['other_failed_fired_count']:6d} {t['avg_cut_read_count']!s:>9s} {t['avg_cut_seconds']!s:>6s} "
              f"{t['p50_fire_call_num']!s:>8s}  {'accept' if t['is_accepted'] else 'reject'}")
        if t["interrupted_runs_text"]:
            print(f"{'':21s}interrupted: {t['interrupted_runs_text']}")
    print(f"\nrule text: {RULE_TEXT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
