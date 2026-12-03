"""#125: first wrong decision in failed 31B runs, and the rule mechanism and harm checks."""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("first_wrong_decision", ROOT / "analysis" / "first_wrong_decision.py")
fwd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fwd)

BASE = '''import os
from typing import Any


def helper(x):
    return x + 1


class Router:
    name = "r"

    def add(self, route):
        self.routes.append(route)
        return route

    def build(self):
        out = []
        for r in self.routes:
            out.append(r)
        return out
'''

REF_PATCH = '''diff --git a/pkg/router.py b/pkg/router.py
--- a/pkg/router.py
+++ b/pkg/router.py
@@ -1,4 +1,5 @@
 import os
+import sys
 from typing import Any


@@ -16,5 +17,6 @@ class Router:
     def build(self):
         out = []
         for r in self.routes:
+            r = r.copy()
             out.append(r)
         return out
diff --git a/tests/test_router.py b/tests/test_router.py
--- a/tests/test_router.py
+++ b/tests/test_router.py
@@ -1,1 +1,2 @@
 x = 1
+y = 2
'''


def run(**kw):
    """One runs-table row with neutral defaults; tests override what they need."""
    row = {
        "run_label": "devset-c31be8-c1", "instance_id": "t_1", "is_resolved": False, "is_passable": True,
        "ended_code": "ended_itself", "call_count": 20, "ref_file_count": 1, "ref_unit_count": 1,
        "ref_files": "pkg/router.py", "ref_units": "pkg/router.py::Router.build", "find_rank_num": 1,
        "first_ref_file_read_num": 3, "first_ref_unit_read_num": 3, "first_edit_num": 5,
        "first_ref_edit_num": 5, "first_ref_unit_edit_num": 5, "first_other_edit_num": None,
        "edit_attempt_count": 1, "edit_fail_count": 0, "ref_edit_fail_count": 0, "is_last_ref_edit_failed": False,
        "is_patch_empty": False, "is_patch_ref_file": True, "patch_units_hit": 1, "patch_units_missed": 0,
        "patch_other_file_count": 0, "reads_after_unit_count": 1, "ref_new_file_count": 0, "unit_read_count": 1,
        "looks_after_unit_count": 0, "is_new_name_searched": False, "missing_name_count": 0, "patch_new_file_count": 0,
    }
    row.update(kw)
    return row


# --- the reference side: files and functions the fix changes ----------------------------------------------

def test_ref_units_are_innermost_functions_and_skip_tests_and_imports():
    ref = fwd.reference_units(REF_PATCH, {"pkg/router.py": BASE})
    assert ref["files"] == ["pkg/router.py"]
    names = [u["name"] for u in ref["units"]]
    assert names == ["Router.build"]          # the import-only module change and the test file are left out
    unit = ref["units"][0]
    assert unit["start"] == 16 and unit["end"] == 20
    assert unit["changed"] == [18]           # inserted after base line 18, inside the loop


def test_edit_location_maps_old_string_to_a_unit():
    ref = fwd.reference_units(REF_PATCH, {"pkg/router.py": BASE})
    assert fwd.edit_target("pkg/router.py", "        for r in self.routes:\n", ref) == "ref_unit"
    assert fwd.edit_target("pkg/router.py", "        self.routes.append(route)", ref) == "ref_file_other"
    assert fwd.edit_target("pkg/other.py", "x = 1", ref) == "other_file"
    assert fwd.edit_target("tests/test_router.py", "x = 1", ref) == "test_file"
    assert fwd.edit_target("pkg/router.py", "not in the file at all", ref) == "ref_file_unknown"


def test_read_sees_fix_location_only_near_changed_lines():
    ref = fwd.reference_units(REF_PATCH, {"pkg/router.py": BASE})
    assert fwd.read_sees_unit("pkg/router.py", 15, 25, ref)
    assert not fwd.read_sees_unit("pkg/router.py", 1, 8, ref)
    assert not fwd.read_sees_unit("pkg/other.py", 1, 150, ref)


def test_patch_hits_and_misses_units():
    ref = fwd.reference_units(REF_PATCH, {"pkg/router.py": BASE})
    agent = REF_PATCH.split("diff --git a/tests")[0]
    hit, missed, other = fwd.patch_units(agent, ref)
    assert (hit, missed, other) == (1, 0, 0)
    wrong_fn = '''diff --git a/pkg/router.py b/pkg/router.py
--- a/pkg/router.py
+++ b/pkg/router.py
@@ -12,3 +12,4 @@ class Router:
     def add(self, route):
         self.routes.append(route)
+        route.added = True
         return route
'''
    assert fwd.patch_units(wrong_fn, ref) == (0, 1, 0)
    scratch = (
        "diff --git a/repro.py b/repro.py\nnew file mode 100644\n--- /dev/null\n+++ b/repro.py\n"
        "@@ -0,0 +1,1 @@\n+print(1)\n"
    )
    assert fwd.patch_units(scratch, ref) == (0, 1, 0)      # a scratch script left in /workspace is not a fix
    assert fwd.patch_units(wrong_fn.replace("pkg/router.py", "pkg/other.py"), ref) == (0, 1, 1)


def test_open_navigator_fix_is_mapped_into_the_task_workspace():
    patch = (
        "diff --git a/packages/llm/src/llm/usage/prices.py b/packages/llm/src/llm/usage/prices.py\n"
        "--- a/packages/llm/src/llm/usage/prices.py\n+++ b/packages/llm/src/llm/usage/prices.py\n"
        "@@ -1,1 +1,2 @@\n x = 1\n+y = 2\n"
        "diff --git a/packages/llm/src/llm/gemini/policy.py b/packages/llm/src/llm/gemini/policy.py\n"
        "--- a/packages/llm/src/llm/gemini/policy.py\n+++ b/packages/llm/src/llm/gemini/policy.py\n"
        "@@ -1,1 +1,2 @@\n a = 1\n+b = 2\n"
        "diff --git a/packages/llm/src/llm/new_mod.py b/packages/llm/src/llm/new_mod.py\n"
        "new file mode 100644\n--- /dev/null\n+++ b/packages/llm/src/llm/new_mod.py\n@@ -0,0 +1,1 @@\n+z = 3\n"
    )
    sources = {"packages/llm/src/llm/usage/prices.py": "x = 1\n", "packages/llm/src/llm/gemini/policy.py": "a = 1\n",
               "packages/llm/src/llm/new_mod.py": None}
    mapped, kept = fwd.to_workspace(patch, sources, present={"llm/usage/prices.py"})
    assert set(kept) == {"llm/usage/prices.py", "llm/new_mod.py"}      # policy.py is not in the workspace
    assert "b/llm/usage/prices.py" in mapped and "policy.py" not in mapped and "packages/" not in mapped


# --- the classifier -----------------------------------------------------------------------------------------

def test_categories_are_the_seven_codes():
    assert fwd.CATEGORIES == (
        "wrong_file", "right_file_wrong_function", "kept_searching_after_right_function", "edit_too_late",
        "edit_failed_unrecovered", "incomplete_multi_place_patch", "other",
    )


def test_wrong_file_when_patch_misses_every_reference_file():
    code, ev = fwd.classify(run(is_patch_ref_file=False, patch_units_hit=0, patch_other_file_count=1,
                                first_ref_edit_num=None, first_ref_unit_edit_num=None, first_other_edit_num=5))
    assert code == "wrong_file"
    assert "pkg/router.py" in ev


def test_wrong_file_when_no_patch_and_reference_file_never_read():
    code, _ = fwd.classify(run(is_patch_empty=True, is_patch_ref_file=False, patch_units_hit=0, edit_attempt_count=0,
                               first_edit_num=None, first_ref_edit_num=None, first_ref_unit_edit_num=None,
                               first_ref_file_read_num=None, first_ref_unit_read_num=None, ended_code="call_cap",
                               call_count=36))
    assert code == "wrong_file"


def test_right_file_wrong_function():
    code, _ = fwd.classify(run(patch_units_hit=0, patch_units_missed=1, first_ref_unit_edit_num=None))
    assert code == "right_file_wrong_function"


def test_kept_searching_when_fix_location_seen_early_and_never_edited():
    code, ev = fwd.classify(run(is_patch_empty=True, is_patch_ref_file=False, patch_units_hit=0, edit_attempt_count=0,
                                first_edit_num=None, first_ref_edit_num=None, first_ref_unit_edit_num=None,
                                first_ref_unit_read_num=6, ended_code="call_cap", call_count=36,
                                reads_after_unit_count=29))
    assert code == "kept_searching_after_right_function"
    assert "6" in ev


def test_edit_too_late_needs_a_capped_run_and_first_edit_after_half_the_calls():
    late = dict(ended_code="call_cap", call_count=36, first_edit_num=25, first_ref_edit_num=25,
                first_ref_unit_edit_num=25, first_ref_unit_read_num=22, first_ref_file_read_num=20,
                patch_units_hit=1, patch_units_missed=1, ref_unit_count=2)
    assert fwd.classify(run(**late))[0] == "edit_too_late"
    # the same run, seen the fix location before half way: kept searching
    assert fwd.classify(run(**{**late, "first_ref_unit_read_num": 9}))[0] == "kept_searching_after_right_function"
    # the run ended itself: the late edit did not make success unlikely
    assert fwd.classify(run(**{**late, "ended_code": "ended_itself"}))[0] == "incomplete_multi_place_patch"
    # exactly half is not after half
    assert fwd.classify(run(**{**late, "first_edit_num": 18, "first_ref_edit_num": 18,
                                   "first_ref_unit_edit_num": 18}))[0] == "incomplete_multi_place_patch"


def test_edit_failed_unrecovered():
    code, _ = fwd.classify(run(is_patch_empty=True, is_patch_ref_file=False, patch_units_hit=0, edit_attempt_count=3,
                               edit_fail_count=3, ref_edit_fail_count=3, first_edit_num=None, first_ref_edit_num=None,
                               first_ref_unit_edit_num=None, is_last_ref_edit_failed=True))
    assert code == "edit_failed_unrecovered"
    code, _ = fwd.classify(run(patch_units_hit=1, patch_units_missed=1, ref_unit_count=2, ref_edit_fail_count=1,
                               edit_fail_count=1, is_last_ref_edit_failed=True))
    assert code == "edit_failed_unrecovered"


def test_incomplete_multi_place_patch_and_other():
    assert fwd.classify(run(patch_units_hit=1, patch_units_missed=2, ref_unit_count=3))[0] == \
        "incomplete_multi_place_patch"
    assert fwd.classify(run(patch_units_hit=1, patch_units_missed=0))[0] == "other"


def test_classify_refuses_a_solved_run():
    try:
        fwd.classify(run(is_resolved=True))
    except ValueError:
        return
    raise AssertionError("a solved run has no first wrong decision")


# --- the rules: at most two sentences, no fixed call number, mechanism and harm -------------------------------

def test_rules_are_short_and_never_force_an_edit_by_call_number():
    assert 1 <= len(fwd.RULES) <= 2
    for code, text in fwd.RULES.items():
        assert code in fwd.CATEGORIES
        sentences = [s for s in text.replace("e.g.", "eg").split(". ") if s.strip()]
        assert len(sentences) <= 2, text
        assert not any(ch.isdigit() for ch in text), text


def test_acceptance_thresholds():
    assert fwd.MIN_CHANGED == 8 and fwd.MAX_INTERRUPTED == 2
    assert fwd.accepted(8, 2) and not fwd.accepted(7, 0) and not fwd.accepted(20, 3)


def test_mechanism_and_harm_predicates_are_defined_for_each_rule():
    for code in fwd.RULES:
        assert isinstance(fwd.rule_changes(run(), code), bool)
        assert isinstance(fwd.rule_interrupts(run(is_resolved=True), code), bool)


KEPT = dict(is_patch_empty=True, is_patch_ref_file=False, patch_units_hit=0, edit_attempt_count=0, first_edit_num=None,
            first_ref_edit_num=None, first_ref_unit_edit_num=None, first_ref_unit_read_num=4, ended_code="call_cap",
            call_count=36, looks_after_unit_count=20, unit_read_count=3)


def test_kept_searching_rule_mechanism_is_strict():
    code = "kept_searching_after_right_function"
    assert fwd.rule_changes(run(**KEPT), code)
    assert not fwd.rule_changes(run(**{**KEPT, "is_passable": False}), code)          # the task cannot pass
    assert not fwd.rule_changes(run(**{**KEPT, "unit_read_count": 1}), code)          # never came back to it
    assert not fwd.rule_changes(run(**{**KEPT, "looks_after_unit_count": 2}), code)   # hardly looked on
    assert not fwd.rule_changes(run(**{**KEPT, "first_ref_unit_read_num": None}), code)  # another category


def test_kept_searching_rule_harm_counts_solved_runs_that_looked_on():
    code = "kept_searching_after_right_function"
    assert fwd.rule_interrupts(run(is_resolved=True, first_ref_unit_read_num=4, looks_after_unit_count=3), code)
    assert not fwd.rule_interrupts(run(is_resolved=True, first_ref_unit_read_num=4, looks_after_unit_count=2), code)
    assert not fwd.rule_interrupts(run(is_resolved=True, first_ref_unit_read_num=None, looks_after_unit_count=9), code)
    assert not fwd.rule_interrupts(run(**KEPT), code)                                  # a failure is not harm


NEW_MODULE = dict(is_patch_empty=True, is_patch_ref_file=False, patch_units_hit=0, edit_attempt_count=0,
                  first_edit_num=None, first_ref_edit_num=None, first_ref_unit_edit_num=None,
                  first_ref_file_read_num=None, first_ref_unit_read_num=None, ref_new_file_count=1, ref_file_count=1,
                  ref_files="pkg/new_mod.py", is_new_name_searched=True, ended_code="ended_itself", call_count=30)


def test_wrong_file_rule_mechanism_needs_a_module_the_fix_creates_and_a_search_for_it():
    code = "wrong_file"
    assert fwd.classify(run(**NEW_MODULE))[0] == "wrong_file"
    assert "creates pkg/new_mod.py" in fwd.classify(run(**NEW_MODULE))[1]
    assert fwd.rule_changes(run(**NEW_MODULE), code)
    assert not fwd.rule_changes(run(**{**NEW_MODULE, "is_new_name_searched": False}), code)
    assert not fwd.rule_changes(run(**{**NEW_MODULE, "ref_new_file_count": 0}), code)
    assert not fwd.rule_changes(run(**{**NEW_MODULE, "patch_new_file_count": 1}), code)


def test_wrong_file_rule_harm_counts_solved_runs_with_a_name_found_nowhere():
    assert fwd.rule_interrupts(run(is_resolved=True, missing_name_count=1), "wrong_file")
    assert not fwd.rule_interrupts(run(is_resolved=True, missing_name_count=0), "wrong_file")


def test_empty_whole_repo_searches_give_the_missing_names():
    miss = {"ost": "error", "oerr": ""}
    assert fwd._empty_names("grep -rn 'class RateLimited' /workspace", miss) == ["RateLimited"]
    assert fwd._empty_names('grep -rnE "def File\\(|def Form\\(" /workspace/fastapi/params.py', miss) == []
    assert fwd._empty_names("grep -n 'def run' pkg/a.py", miss) == []                   # one file, not recursive
    found = {"ost": "ok", "oerr": ""}
    assert fwd._empty_names("grep -rn 'class RateLimited' /workspace", found) == []
    nothing = {"ost": "error", "oerr": "No Python file contains x. Try a shorter or different name from the issue.\n"}
    assert fwd._empty_names('python3 /tmp/h/find.py prompt_version "security scope"', nothing) == ["prompt_version"]


# --- the committed table -------------------------------------------------------------------------------------

def test_committed_table_has_one_row_per_failed_run():
    rows = list(csv.DictReader((ROOT / "analysis" / "first_wrong_decision.csv").open()))
    assert list(rows[0].keys()) == ["run_label", "instance_id", "category_code", "evidence_text", "is_passable"]
    assert len(rows) == 216
    assert len({(r["run_label"], r["instance_id"]) for r in rows}) == 216
    assert {r["category_code"] for r in rows} <= set(fwd.CATEGORIES)
    assert {r["run_label"] for r in rows} == set(fwd.LABELS)
    runs = list(csv.DictReader((ROOT / "analysis" / "first_wrong_decision_runs.csv").open()))
    assert len(runs) == 294
    assert sum(r["is_resolved"] == "True" for r in runs) == 78
