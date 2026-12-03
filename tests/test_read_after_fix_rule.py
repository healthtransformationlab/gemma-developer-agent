"""#129: rule version 2 for kept-searching runs (N reads after the fix location), mechanism and harm by N."""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("read_after_fix_rule", ROOT / "analysis" / "read_after_fix_rule.py")
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)

KEPT = "kept_searching_after_right_function"
SOURCE = "import os\n\n\ndef a():\n    return 1\n\n\ndef b(x):\n    y = x + 1\n    return y\n"


def read(path="pkg/a.py", sl=None, el=None, ok=True):
    return {"name": "read_file", "fp": path, "sl": sl, "el": el, "cmd": None,
            "sc": "STATUS_CODE_OK" if ok else "STATUS_CODE_ERROR", "ost": "ok" if ok else "error"}


def command(cmd, out=None):
    return {"name": "run_command", "fp": None, "sl": None, "el": None, "cmd": cmd, "oout": out,
            "sc": "STATUS_CODE_OK", "ost": "ok"}


def run(**over):
    base = {"run_label": "devset-c31be8-c1", "instance_id": "t_1", "is_resolved": "False", "is_passable": "True",
            "category_code": KEPT, "call_count": "", "call_codes_text": "", "decision_call_num": "",
            "fix_lines_anchor_num": "", "own_edit_lines_anchor_num": "", "own_edit_anchor_source_code": "lines",
            "edit_file_open_anchor_num": "", "turn_count": "10", "turn_seconds": "80"}
    base.update({k: ("" if v is None else str(v)) for k, v in over.items()})
    if not base["call_count"]:
        base["call_count"] = str(len(base["call_codes_text"]))
    return base


# --- what a call shows, and where an edit lands --------------------------------------------------------------

def test_shown_ranges_for_read_file_sed_and_cat():
    assert rr.shown_ranges(read("/workspace/pkg/a.py", "10", "400")) == [("pkg/a.py", 10, 159)]   # 150-line cap
    assert rr.shown_ranges(read("pkg/a.py")) == [("pkg/a.py", 1, 150)]
    assert rr.shown_ranges(read("pkg/a.py", "1", "40", ok=False)) == []
    assert rr.shown_ranges(command("sed -n '20,40p' pkg/a.py")) == [("pkg/a.py", 20, 40)]
    assert rr.shown_ranges(command("cat pkg/a.py")) == [("pkg/a.py", 1, 120)]
    assert rr.shown_ranges(command("grep -n 'def b' pkg/a.py")) == []        # a search, not a range on screen
    assert rr.shown_ranges(command("cat > pkg/a.py <<'EOF'\nx = 1\nEOF")) == []  # a write


def test_edit_location_from_old_text_escaped_text_and_edit_py_output():
    sources = {"pkg/a.py": SOURCE}
    edit = {"name": "edit_file", "old_s": "    y = x + 1\n    return y"}
    assert rr.edit_location(edit, "pkg/a.py", sources) == ("pkg/a.py", 9, 10)
    escaped = {"name": "edit_file", "old_s": "    y = x + 1\\n    return y"}         # sent with a literal \n
    assert rr.edit_location(escaped, "pkg/a.py", sources) == ("pkg/a.py", 9, 10)
    assert rr.edit_location({"name": "edit_file", "old_s": ""}, "pkg/a.py", sources) == ("pkg/a.py", None, None)
    assert rr.edit_location(edit, "pkg/other.py", sources) == ("pkg/other.py", None, None)  # no base source
    tool = command("python3 /tmp/h/edit.py pkg/a.py <<'X'\n<<<<<<< SEARCH\nzzz\n=======\nq\n>>>>>>> REPLACE\nX",
                   out="replaced: matched lines 4-5")
    assert rr.edit_location(tool, "pkg/a.py", sources) == ("pkg/a.py", 4, 5)
    assert rr.edit_location({"name": "write_file"}, "pkg/a.py", sources) == ("pkg/a.py", None, None)


def test_call_codes_one_letter_per_paid_call():
    events = [
        {"look": False, "edit": None, "edit_ok": True},           # O: a test run or a script
        {"look": True, "edit": None, "edit_ok": True},            # R: a read
        {"look": False, "edit": "ref_unit", "edit_ok": True},     # E: a library edit
        {"look": False, "edit": "other_file", "edit_ok": True},   # E
        {"look": False, "edit": "test_file", "edit_ok": True},    # T: another workspace file
        {"look": False, "edit": "ref_unit", "edit_ok": False},    # A: a failed edit
    ]
    assert rr.call_codes(events) == "OREETA"


# --- when the trigger fires ----------------------------------------------------------------------------------

def test_fire_call_counts_reads_after_the_anchor():
    assert rr.fire_call("ORRRRRRE", 2, 3, 8, False) == 5           # reads at calls 3, 4, 5
    assert rr.fire_call("ORRRRRRE", 2, 6, 8, False) is None        # only 4 reads before the edit
    assert rr.fire_call("ORRORORR", 1, 3, None, False) == 5        # other calls neither count nor reset
    assert rr.fire_call("ORRRRRRE", None, 3, 8, False) is None     # never saw the place
    assert rr.fire_call("ORRRRRRE", 1, 3, 3, False) is None        # the stop comes first


def test_an_edit_ends_the_count_or_restarts_it():
    assert rr.fire_call("ORRERRRR", 1, 3, None, False) is None     # the rule is spent at the first library edit
    assert rr.fire_call("ORRTRRRR", 1, 3, None, False) == 5        # a test-file edit does not end it
    assert rr.fire_call("ORRTRRRR", 1, 3, None, True) == 7         # "since its last edit": it restarts
    assert rr.fire_call("ORRERRRR", 1, 3, None, True) == 7
    assert rr.fire_call("ORRARRRR", 1, 3, None, True) == 5         # a failed edit is not an edit


# --- mechanism and harm --------------------------------------------------------------------------------------

def test_a_changed_failure_is_kept_searching_with_a_call_left_to_cut():
    long = run(call_codes_text="O" + "R" * 12 + "O", fix_lines_anchor_num=2)  # 11 reads after call 2, no edit
    assert rr.changes_failure(long, "fix_lines", 10)                          # fires at call 12 of 14
    assert not rr.changes_failure(long, "fix_lines", 12)                      # only 11 reads: never fires
    last = run(call_codes_text="ORRRR", fix_lines_anchor_num=1)
    assert not rr.changes_failure(last, "fix_lines", 4)                       # fires on the last call: none cut
    assert not rr.changes_failure({**long, "category_code": "wrong_file"}, "fix_lines", 10)
    assert not rr.changes_failure({**long, "is_resolved": "True"}, "fix_lines", 10)
    edited = run(call_codes_text="ORRRRERRR", fix_lines_anchor_num=1, decision_call_num=6)
    assert not rr.changes_failure(edited, "fix_lines", 4)                     # fires at 5, and 6 is the edit
    assert rr.changes_failure(edited, "fix_lines", 3)                         # fires at 4, 5 was one read more


def test_an_interrupted_solved_run_reads_on_before_its_solving_edit():
    solved = run(is_resolved=True, category_code="", call_codes_text="ORRRRRRRRE", fix_lines_anchor_num=1,
                 decision_call_num=10)
    assert rr.interrupts_solved(solved, "fix_lines", 6)                       # fires at 7, edits at 10
    assert not rr.interrupts_solved(solved, "fix_lines", 8)                   # fires at 9, next call edits
    empty = {**solved, "decision_call_num": ""}                               # its empty patch passes
    assert not rr.interrupts_solved(empty, "fix_lines", 6)
    assert not rr.interrupts_solved({**solved, "is_resolved": "False"}, "fix_lines", 6)


def test_each_proxy_reads_its_own_anchor_and_only_edit_file_open_restarts():
    r = run(call_codes_text="ORRTRRRRRO", fix_lines_anchor_num=1, own_edit_lines_anchor_num=3,
            edit_file_open_anchor_num=1)
    assert rr.PROXIES == ("fix_lines", "own_edit_lines", "edit_file_open")
    assert rr.changes_failure(r, "fix_lines", 6)          # reads 2, 3, 5, 6, 7, 8 -> fires at 8
    assert not rr.changes_failure(r, "own_edit_lines", 6)  # reads 5..9 after call 3: only five
    assert not rr.changes_failure(r, "edit_file_open", 6)  # restarts at the edit on call 4: five reads after it
    assert rr.changes_failure(r, "edit_file_open", 4)      # fires at 8


def test_fire_table_counts_by_proxy_and_n_and_applies_the_pass_mark():
    fail = run(call_codes_text="O" + "R" * 20 + "O", fix_lines_anchor_num=1, own_edit_lines_anchor_num=1,
               edit_file_open_anchor_num=1, turn_count=10, turn_seconds=80)
    solved = run(is_resolved=True, category_code="", call_codes_text="ORRRRRRRE", fix_lines_anchor_num=1,
                 own_edit_lines_anchor_num=1, edit_file_open_anchor_num=1, decision_call_num=9, turn_count=5,
                 turn_seconds=10)
    other = run(category_code="wrong_file", call_codes_text="O" + "R" * 20, fix_lines_anchor_num=1)
    rows = rr.fire_table([fail] * 8 + [solved] * 3 + [other])
    assert rr.READ_COUNTS == (6, 8, 10, 12)
    assert [(r["proxy_code"], r["trigger_read_count"]) for r in rows] == \
        [(p, n) for p in rr.PROXIES for n in rr.READ_COUNTS]
    first = rows[0]                                        # fix_lines, N = 6
    assert first["changed_failure_count"] == 8 and first["changed_passable_count"] == 8
    assert first["interrupted_solved_count"] == 3          # fires at 7; the solving edit is call 9
    assert first["other_failed_fired_count"] == 1
    assert first["is_accepted"] is False
    assert first["avg_cut_read_count"] == 14.0             # reads 8..21 after firing at call 7
    assert first["avg_cut_seconds"] == round(14 * 8.0, 1)  # 8.0 s a model turn in the failed runs
    assert first["p50_fire_call_num"] == 7
    assert first["interrupted_runs_text"] == "t_1 (devset-c31be8-c1) x3"
    eight = next(r for r in rows if r["proxy_code"] == "fix_lines" and r["trigger_read_count"] == 8)
    assert eight["interrupted_solved_count"] == 0 and eight["is_accepted"] is True


# --- the rule text -------------------------------------------------------------------------------------------

def test_rule_text_is_two_sentences_with_a_read_count_and_no_call_number():
    text = rr.RULE_TEXT
    sentences = [s for s in text.split(". ") if s.strip()]
    assert len(sentences) <= 2, text
    assert "read" in text.lower()
    assert not re.search(r"\bcalls?\s+\d|\d+\s+(tool\s+)?calls?\b|\bturns?\s+\d|\d+\s+turns?\b", text), text
    counts = [int(n) for n in re.findall(r"\d+", text)]
    assert len(counts) == 1 and counts[0] in rr.READ_COUNTS, text            # the one number is the read count


# --- the committed tables ------------------------------------------------------------------------------------

def _csv(name):
    with (ROOT / "analysis" / name).open(newline="") as fh:
        return list(csv.DictReader(fh))


def test_runs_table_agrees_with_the_first_wrong_decision_tables():
    runs = _csv("read_after_fix_rule_runs.csv")
    assert len(runs) == 294 and sum(r["is_resolved"] == "True" for r in runs) == 78
    base = {(r["run_label"], r["instance_id"]): r for r in _csv("first_wrong_decision_runs.csv")}
    cats = {(r["run_label"], r["instance_id"]): r["category_code"] for r in _csv("first_wrong_decision.csv")}
    for r in runs:
        key = (r["run_label"], r["instance_id"])
        assert r["fix_lines_anchor_num"] == base[key]["first_ref_unit_read_num"], key
        assert int(r["call_count"]) == len(r["call_codes_text"]) == int(base[key]["call_count"]), key
        if r["is_resolved"] == "False":
            assert r["category_code"] == cats[key], key
            assert r["decision_call_num"] == base[key]["first_edit_num"], key


def test_results_table_is_the_recomputation_of_the_runs_table():
    got = _csv("read_after_fix_rule.csv")
    want = rr.fire_table(_csv("read_after_fix_rule_runs.csv"))
    assert len(got) == len(rr.PROXIES) * len(rr.READ_COUNTS)
    assert [{k: str(v) for k, v in w.items()} for w in want] == got
