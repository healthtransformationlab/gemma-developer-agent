"""Pure parts of the E4B CPU checks (#152): broken patches (A) and a self-check signal for a retry (B)."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("e4b_failure_checks", ROOT / "analysis" / "e4b_failure_checks.py")
ef = importlib.util.module_from_spec(spec)
sys.modules["e4b_failure_checks"] = ef
spec.loader.exec_module(ef)

PATCH = """diff --git a/pkg/core.py b/pkg/core.py
index 1..2 100644
--- a/pkg/core.py
+++ b/pkg/core.py
@@ -1,2 +1,3 @@
 x = 1
+y = 2
 w = 0
diff --git a/tests/test_core.py b/tests/test_core.py
--- a/tests/test_core.py
+++ b/tests/test_core.py
@@ -1 +1,2 @@
 import pkg
+assert pkg
diff --git a/pyproject.toml b/pyproject.toml
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -1 +1,2 @@
 [project]
+name = "x"
diff --git a/pkg/new_mod.py b/pkg/new_mod.py
new file mode 100644
--- /dev/null
+++ b/pkg/new_mod.py
@@ -0,0 +1 @@
+def f(): pass
diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1 +1,2 @@
 # x
+more
"""


def test_marks_are_the_preregistered_ones():
    assert ef.A_MIN_SHARE == 0.60 and ef.A_MIN_BROKEN == 8
    assert ef.B_MIN_FAILING_SHARE == 0.30 and ef.B_MAX_SOLVED_SHARE == 0.10
    assert ef.IDLE_CALLS == 10 and ef.IDLE_SECONDS == 150


def test_strip_protected_drops_tests_and_runner_config_like_the_grader():
    kept = ef.strip_protected(PATCH)
    assert "pkg/core.py" in kept and "pkg/new_mod.py" in kept and "README.md" in kept
    assert "tests/test_core.py" not in kept and "pyproject.toml" not in kept
    assert ef.strip_protected("") == "" and ef.strip_protected(None) == ""


def test_strip_protected_keeps_only_test_sections_out():
    only_tests = PATCH.split("diff --git a/pyproject.toml")[0].split("diff --git a/tests")[1]
    assert ef.strip_protected("diff --git a/tests" + only_tests) == ""


def test_changed_py_files_lists_python_files_left_after_the_strip():
    assert ef.changed_py_files(ef.strip_protected(PATCH)) == ["pkg/core.py", "pkg/new_mod.py"]


def test_changed_py_files_leaves_out_a_deleted_file():
    patch = "diff --git a/pkg/gone.py b/pkg/gone.py\n--- a/pkg/gone.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-x = 1\n"
    assert ef.changed_py_files(patch) == []


def test_module_name_by_rule():
    assert ef.module_name("fastapi/dependencies/utils.py") == "fastapi.dependencies.utils"
    assert ef.module_name("rich/__init__.py") == "rich"
    assert ef.module_name("python/health_transformation_lab_nlp/labels.py") == "health_transformation_lab_nlp.labels"
    assert ef.module_name("src/pkg/mod.py") == "pkg.mod"
    assert ef.module_name("setup.py") is None
    assert ef.module_name("python/scripts/10_build_study.py") is None
    assert ef.module_name("docs_src/app/main.py") is None
    assert ef.module_name("tests/test_core.py") is None


def test_module_name_follows_the_package_dirs_when_given():
    dirs = {"python/pkg", "python/pkg/sub"}
    assert ef.module_name("python/pkg/sub/m.py", package_dirs=dirs) == "pkg.sub.m"
    assert ef.module_name("python/scripts/run.py", package_dirs=dirs) is None


def test_compile_error():
    assert ef.compile_error("x = 1\n", "a.py") is None
    err = ef.compile_error("def f(:\n    pass\n", "a.py")
    assert err and err.startswith("line 1")


def test_catch_code_counts_only_a_break_the_patch_made():
    assert ef.catch_code(True, False, True, True) == "compile"
    assert ef.catch_code(True, False, True, False) == "compile"
    assert ef.catch_code(True, True, True, False) == "import"
    assert ef.catch_code(True, True, False, False) == "none"      # did not import before either: not judged
    assert ef.catch_code(False, False, True, True) == "none"      # did not compile before either
    assert ef.catch_code(True, True, True, True) == "none"
    assert ef.catch_code(True, True, None, None) == "none"        # no module to import


def _call(name, ok=True, **args):
    return {"function_name": name, "arguments": args, "is_ok": ok}


def test_edit_path_code():
    assert ef.edit_path_code([_call("read_file"), _call("edit_file")]) == "edit_file"
    assert ef.edit_path_code([_call("run_command", command="python3 /tmp/h/edit.py a.py OLD NEW")]) == "edit_py"
    assert ef.edit_path_code([_call("edit_file"), _call("run_command", command="python3 /tmp/h/edit.py x")]) == "both"
    assert ef.edit_path_code([_call("write_file")]) == "write_file"
    assert ef.edit_path_code([_call("edit_file", ok=False), _call("read_file")]) == "none"
    assert ef.edit_path_code([_call("run_command", command="python3 /tmp/h/find.py name")]) == "none"


def test_edit_counts():
    calls = [_call("edit_file"), _call("edit_file", ok=False), _call("write_file"),
             _call("run_command", command="python3 /tmp/h/edit.py a b c"),
             _call("run_command", command="python3 /tmp/h/edit.py a b c", ok=False)]
    assert ef.edit_counts(calls) == {"edit_file_count": 1, "edit_py_count": 1, "write_file_count": 1}


TEST_PATCH = """diff --git a/tests/test_core.py b/tests/test_core.py
--- a/tests/test_core.py
+++ b/tests/test_core.py
@@ -1 +1,2 @@
 import pkg
+def test_new(): pass
diff --git a/tests/test_brand_new.py b/tests/test_brand_new.py
new file mode 100644
--- /dev/null
+++ b/tests/test_brand_new.py
@@ -0,0 +1 @@
+def test_x(): pass
diff --git a/tests/conftest.py b/tests/conftest.py
--- a/tests/conftest.py
+++ b/tests/conftest.py
@@ -1 +1,2 @@
 import pytest
+X = 1
"""


def test_existing_test_files_are_the_test_patch_files_already_there():
    base = {"tests/test_core.py", "tests/conftest.py", "pkg/core.py"}
    assert ef.existing_test_files(TEST_PATCH, base) == ["tests/test_core.py"]
    assert ef.existing_test_files(TEST_PATCH, {"pkg/core.py"}) == []


def test_name_rule_test_files():
    base = {"tests/test_core.py", "tests/test_core_extra.py", "tests/core_test.py", "tests/test_other.py",
            "pkg/core.py", "tests/test_init.py"}
    assert ef.name_rule_test_files(["pkg/core.py"], base) == [
        "tests/core_test.py", "tests/test_core.py", "tests/test_core_extra.py"]
    assert ef.name_rule_test_files(["pkg/__init__.py"], base) == []


def test_broken_tests():
    base = {"t::a": "passed", "t::b": "passed", "t::c": "failed", "t::d": "passed", "t::e": "passed"}
    patch = {"t::a": "passed", "t::b": "failed", "t::c": "failed", "t::d": "error", "t::e": "skipped"}
    assert ef.broken_tests(base, patch) == ["t::b", "t::d"]
    assert ef.broken_tests({"t::a": "passed"}, {}) == ["t::a"]          # gone: the module no longer collects
    assert ef.broken_tests({}, {"t::a": "failed"}) == []


def test_junit_outcomes(tmp_path):
    xml = tmp_path / "j.xml"
    xml.write_text("""<?xml version="1.0"?><testsuites><testsuite>
<testcase classname="tests.test_core" name="test_a" />
<testcase classname="tests.test_core" name="test_b"><failure message="x"/></testcase>
<testcase classname="tests.test_core" name="test_c"><error message="x"/></testcase>
<testcase classname="tests.test_core" name="test_d"><skipped message="x"/></testcase>
<testcase classname="" name="tests.test_broken"><error message="collection failure"/></testcase>
</testsuite></testsuites>""")
    got = ef.junit_outcomes(xml)
    assert got["tests.test_core::test_a"] == "passed"
    assert got["tests.test_core::test_b"] == "failed"
    assert got["tests.test_core::test_c"] == "error"
    assert got["tests.test_core::test_d"] == "skipped"
    assert got["::tests.test_broken"] == "error"
    assert ef.junit_outcomes(tmp_path / "missing.xml") == {}


def test_idle_budget():
    assert ef.idle_budget(9, 102.0) == {"calls_left_count": 31, "seconds_left": 198.0, "is_idle": True}
    assert ef.idle_budget(31, 100.0)["is_idle"] is False       # 9 calls left
    assert ef.idle_budget(30, 150.0)["is_idle"] is True        # exactly 10 calls and 150 s
    assert ef.idle_budget(30, 151.0)["is_idle"] is False
    assert ef.idle_budget(5, 10.0, max_calls=36, max_seconds=480)["calls_left_count"] == 31


def test_share_passes():
    assert ef.a_passes(6, 10) and not ef.a_passes(5, 10) and not ef.a_passes(6, 7)
    assert ef.b_passes(3, 10, 1, 10) and not ef.b_passes(2, 10, 0, 10) and not ef.b_passes(3, 10, 2, 10)
    assert not ef.b_passes(3, 10, 0, 0)


def test_summarize_reference_splits_runs_by_the_reference_control(capsys):
    runs = [{"instance_id": "a", "is_resolved": "false", "is_flagged": "true"},
            {"instance_id": "a", "is_resolved": "true", "is_flagged": "false"},
            {"instance_id": "b", "is_resolved": "false", "is_flagged": "true"},
            {"instance_id": "b", "is_resolved": "true", "is_flagged": "true"},
            {"instance_id": "c", "is_resolved": "false", "is_flagged": ""}]
    ref = [{"instance_id": "a", "is_reference_flagged": "false"}, {"instance_id": "b", "is_reference_flagged": "true"},
           {"instance_id": "c", "is_reference_flagged": ""}]
    got = ef.summarize_reference(runs, ref)
    assert got["false"] == {"failing": 1, "flagged_failing": 1, "solved": 1, "flagged_solved": 0}
    assert got["true"] == {"failing": 1, "flagged_failing": 1, "solved": 1, "flagged_solved": 1}
