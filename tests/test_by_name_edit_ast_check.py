"""#94: by-name function replace + ast.parse restore estimate (analysis/by_name_edit_ast_check.py)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "by_name_edit_ast_check", ROOT / "analysis" / "by_name_edit_ast_check.py"
)
bn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bn)

FILE = '''\
def alpha(x):
    return x + 1

def beta(y):
    a = y * 2
    return a

def long_fn():
''' + "\n".join(f"    x{i} = {i}" for i in range(90)) + "\n    return x0\n"


def test_failure_kind_from_output_text():
    assert bn.failure_kind("Error: old_string not found in file") == "not_found"
    assert bn.failure_kind(
        "Failed to replace: old_string not found. Ensure you're not escaping content incorrectly"
    ) == "not_found"
    assert bn.failure_kind("Target string occurs 3 times") == "ambiguous"
    assert bn.failure_kind("Tool call budget exhausted (36 calls)") == "other"
    assert bn.failure_kind("") == "ok"
    assert bn.failure_kind(None, status_code="STATUS_CODE_OK") == "ok"
    assert bn.failure_kind(None, status_code="STATUS_CODE_ERROR") == "other"


def test_single_function_span_and_length():
    old = "def beta(y):\n    a = y * 2\n    return a\n"
    info = bn.function_span_info(old_string=old, file_text=None)
    assert info["is_single_function"] is True
    assert info["function_name"] == "beta"
    assert info["function_line_count"] == 3
    assert info["is_retype_risk"] is False


def test_partial_old_string_uses_enclosing_from_file():
    old = "    a = y * 2\n    return a\n"
    info = bn.function_span_info(old_string=old, file_text=FILE)
    assert info["is_single_function"] is True
    assert info["function_name"] == "beta"
    assert info["function_line_count"] == 3


def test_long_function_is_retype_risk():
    # extract long_fn body as old_string covering the whole def
    start = FILE.index("def long_fn")
    end = len(FILE)
    info = bn.function_span_info(old_string=FILE[start:end], file_text=FILE)
    assert info["is_single_function"] is True
    assert info["function_line_count"] > 80
    assert info["is_retype_risk"] is True


def test_multi_function_or_module_level_not_single():
    old = "def alpha(x):\n    return x + 1\n\ndef beta(y):\n    return y\n"
    info = bn.function_span_info(old_string=old, file_text=None)
    assert info["is_single_function"] is False


def test_syntax_break_from_command_output():
    assert bn.syntax_break_from_command("SyntaxError: invalid syntax") is True
    assert bn.syntax_break_from_command("py_compile failed") is True
    assert bn.syntax_break_from_command("3 passed in 0.1s") is False


def test_syntax_break_via_replay_apply():
    old = "    return a\n"
    new = "    return a +\n"
    # incomplete expression → parse fails after apply inside beta
    file_after_ok = FILE.replace("    return a\n", "    return a + 1\n", 1)
    assert bn.ast_ok(file_after_ok) is True
    broken = bn.apply_replacement(FILE, old, "    return a +\n")
    assert broken is not None
    assert bn.ast_ok(broken) is False


def test_by_name_would_avoid_failed_single_short_fn():
    row = bn.classify_edit({
        "old_string": "def beta(y):\n    a = y * 2\n    return a\n",
        "new_string": "def beta(y):\n    return y * 2\n",
        "filepath": "m.py",
        "error_text": "old_string not found",
        "status_code": "STATUS_CODE_ERROR",
        "file_text_before": FILE,
        "next_command_text": "",
    })
    assert row["failure_kind_code"] == "not_found"
    assert row["is_single_function"] is True
    assert row["is_by_name_avoidable"] is True


def test_ast_check_would_catch_replay_syntax_break():
    row = bn.classify_edit({
        "old_string": "    return a\n",
        "new_string": "    return a +\n",
        "filepath": "m.py",
        "error_text": "",
        "status_code": "STATUS_CODE_OK",
        "file_text_before": FILE,
        "next_command_text": "",
    })
    assert row["failure_kind_code"] == "ok"
    assert row["is_syntax_break"] is True
    assert row["syntax_break_source_code"] == "replay_ast"
    assert row["is_ast_check_catchable"] is True


def test_task_first_fail_never_followed_by_success():
    edits = [
        {"failure_kind_code": "ok", "call_num": 1},
        {"failure_kind_code": "not_found", "call_num": 2},
        {"failure_kind_code": "not_found", "call_num": 3},
    ]
    assert bn.first_fail_never_succeeded(edits) is True
    edits2 = [
        {"failure_kind_code": "not_found", "call_num": 1},
        {"failure_kind_code": "ok", "call_num": 2},
    ]
    assert bn.first_fail_never_succeeded(edits2) is False
    assert bn.first_fail_never_succeeded([{"failure_kind_code": "ok", "call_num": 1}]) is False
