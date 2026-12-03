"""#92: CPU estimates for function-scoped reads and restart-after-edit (analysis/context_time_two_changes.py)."""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "context_time_two_changes", ROOT / "analysis" / "context_time_two_changes.py"
)
ct = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ct)


SRC = '''\
"""module"""

def alpha(x):
    return x + 1

def beta(y):
    a = y * 2
    return a

class C:
    def method(self):
        return 3
'''


def test_est_tokens_is_chars_over_four():
    assert ct.est_tokens("abcd") == 1
    assert ct.est_tokens("a" * 400) == 100


def test_enclosing_function_text_via_ast():
    # line 6 is inside beta (1-indexed content as read_file returns it)
    text, how = ct.enclosing_function_text(SRC, prefer_line=6)
    assert how == "ast"
    assert "def beta" in text and "return a" in text
    assert "def alpha" not in text


def test_enclosing_function_falls_back_to_line_count_when_not_python():
    raw = "not python {\n  foo\n  bar\n}\n"
    text, how = ct.enclosing_function_text(raw, prefer_line=2, start_line=10, end_line=40)
    assert how == "line_count"
    # 31 lines in the requested range → placeholder of that many newlines' worth
    assert text.count("\n") + 1 == 31


def test_is_context_overflow_text():
    assert ct.is_context_overflow_text(
        "LLM.BadRequestError: ContextWindowExceededError: This model's maximum context length is 32768"
    )
    assert ct.is_context_overflow_text("max_model_len exceeded")
    assert not ct.is_context_overflow_text("rich/prompt.py and the prompt says hello")
    assert not ct.is_context_overflow_text("")


def test_fit_seconds_per_1k_tokens():
    # turn_s = 2 + 0.001 * input_tokens  → 1.0 seconds per 1k tokens
    xs = [1000, 2000, 3000, 4000]
    ys = [2 + 0.001 * x for x in xs]
    slope_per_token, intercept, n = ct.fit_seconds_per_input_token(xs, ys)
    assert n == 4
    assert abs(slope_per_token * 1000 - 1.0) < 1e-9
    assert abs(intercept - 2.0) < 1e-9


def test_thoughts_resent_when_input_grows_by_prior_output_and_tools():
    turns = [
        {"input_tokens": 1000, "output_tokens": 100, "read_chars": 0, "cmd_chars": 0},
        {"input_tokens": 1000 + 100 + 400, "output_tokens": 50, "read_chars": 1600, "cmd_chars": 0},
        {"input_tokens": 1500 + 50 + 200, "output_tokens": 20, "read_chars": 0, "cmd_chars": 800},
    ]
    # chars/4: 1600→400, 800→200
    assert ct.thoughts_seem_resent(turns) is True


def test_thoughts_not_resent_when_input_stays_flat():
    turns = [
        {"input_tokens": 5000, "output_tokens": 200, "read_chars": 0, "cmd_chars": 0},
        {"input_tokens": 5100, "output_tokens": 200, "read_chars": 4000, "cmd_chars": 0},
        {"input_tokens": 5200, "output_tokens": 200, "read_chars": 4000, "cmd_chars": 0},
    ]
    assert ct.thoughts_seem_resent(turns) is False


def test_token_shares_from_cumulative_chars():
    turns = [
        {"input_tokens": 1000, "output_tokens": 100, "read_chars": 0, "cmd_chars": 0, "message": "hi"},
        {"input_tokens": 2000, "output_tokens": 50, "read_chars": 2000, "cmd_chars": 400, "message": "next"},
    ]
    shares = ct.token_shares(turns)
    # after turn 2: read 500, cmd 100, prior messages est_tokens("hi")+... cumulative prior thoughts
    assert shares["read_file_input_token_share"] is not None
    assert 0 <= shares["read_file_input_token_share"] <= 1
    assert 0 <= shares["run_command_input_token_share"] <= 1
    assert 0 <= shares["prior_thought_input_token_share"] <= 1


def test_simulate_function_reads_reduces_peak():
    long_fn = "def big():\n" + ("    x = 1\n" * 50) + "    return x\n"
    trailing = "def other():\n    return 2\n"
    content = long_fn + trailing
    events = [
        {"kind": "model_turn", "input_tokens": 1000, "output_tokens": 10, "message": "plan", "seconds": 1.0},
        {"kind": "read_file", "content": content, "start_line": 1, "end_line": 54},
        {"kind": "model_turn", "input_tokens": 1000 + ct.est_tokens(content), "output_tokens": 10,
         "message": "ok", "seconds": 2.0},
    ]
    base_peak = max(e["input_tokens"] for e in events if e["kind"] == "model_turn")
    sim = ct.simulate_function_reads(events, base_input0=1000)
    assert sim["peak_input_tokens"] < base_peak
    assert sim["read_method_code"] in ("ast", "mixed", "line_count")


def test_simulate_restart_after_first_edit_cuts_history():
    events = [
        {"kind": "model_turn", "input_tokens": 5000, "output_tokens": 200,
         "message": "early plan", "seconds": 5.0},
        {"kind": "read_file", "content": "def f():\n    return 1\n", "start_line": 1, "end_line": 2},
        {"kind": "model_turn", "input_tokens": 8000, "output_tokens": 100,
         "message": " ".join(["word"] * 300), "seconds": 6.0},
        {"kind": "edit_file", "filepath": "a.py"},
        {"kind": "model_turn", "input_tokens": 12000, "output_tokens": 50,
         "message": "after edit", "seconds": 8.0},
        {"kind": "model_turn", "input_tokens": 13000, "output_tokens": 50,
         "message": "later", "seconds": 9.0},
    ]
    issue = "Fix the bug in f."
    sim = ct.simulate_restart_after_edit(events, issue_text=issue, handover_words=150)
    # after restart, later peaks should be far below 13000
    assert sim["peak_input_tokens"] < 12000
    assert sim["restart_applied"] is True
    assert sim["handover_word_count"] == 150


def test_task_row_combines_baseline_and_both_simulations():
    events = [
        {"kind": "model_turn", "input_tokens": 2000, "output_tokens": 100, "message": "a " * 200, "seconds": 3.0},
        {"kind": "read_file", "content": SRC, "start_line": 1, "end_line": 14},
        {"kind": "model_turn", "input_tokens": 3500, "output_tokens": 80, "message": "b " * 200, "seconds": 4.0},
        {"kind": "edit_file", "filepath": "m.py"},
        {"kind": "model_turn", "input_tokens": 5000, "output_tokens": 40, "message": "c", "seconds": 5.0},
    ]
    meta = {
        "run_label": "devset-c31be8fix-c1",
        "instance_id": "fastapi_1",
        "is_resolved": True,
        "ended_code": "ended_itself",
        "issue_text": "Problem: fix beta.",
        "error_blob": "",
    }
    row = ct.task_row(meta, events, seconds_per_input_token=0.001)
    assert row["run_family_code"] == "scratch_fix"
    assert row["peak_input_tokens"] == 5000
    assert row["is_context_overflow"] is False
    assert row["fn_read_peak_input_tokens"] <= row["peak_input_tokens"]
    assert row["restart_peak_input_tokens"] <= row["peak_input_tokens"]
    assert "fn_read_seconds_saved" in row and "restart_seconds_saved" in row
    assert set(ct.COLUMNS) <= set(row)
