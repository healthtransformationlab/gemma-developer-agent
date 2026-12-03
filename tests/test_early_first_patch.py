"""Pure parts of the early-first-edit timing table (#128)."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("early_first_patch", ROOT / "analysis" / "early_first_patch.py")
ef = importlib.util.module_from_spec(spec)
sys.modules["early_first_patch"] = ef
spec.loader.exec_module(ef)

SECOND = 1_000_000_000


def _span(name, seconds, status="STATUS_CODE_OK"):
    return {"name": name, "st": str(100 * SECOND + int(seconds * SECOND)), "status_code": status}


def test_first_edit_counts_calls_without_the_skill_install():
    spans = [_span("run_skill_script", 1), _span("run_command", 2), _span("read_file", 3), _span("edit_file", 10.5),
             _span("edit_file", 20)]
    assert ef.first_edit(spans, 100 * SECOND) == (3, 10.5)


def test_first_edit_counts_a_failed_edit_as_the_first_edit():
    spans = [_span("read_file", 1), _span("edit_file", 4, "STATUS_CODE_ERROR"), _span("edit_file", 9)]
    assert ef.first_edit(spans, 100 * SECOND) == (2, 4.0)


def test_a_run_that_never_edits_has_no_first_edit():
    spans = [_span("run_skill_script", 1), _span("read_file", 2), _span("write_file", 3)]
    assert ef.first_edit(spans, 100 * SECOND) == (None, None)


def test_buckets_are_closed_on_the_right():
    assert [ef.edit_bucket(n) for n in (1, 10, 11, 20, 21, 36, None)] == [
        "1-10", "1-10", "11-20", "11-20", "21+", "21+", "never"
    ]


def test_summary_counts_capped_runs_without_an_early_edit_and_solves_by_bucket():
    rows = [
        {"ended_code": "call_cap", "first_edit_call_num": "", "is_edit_by_call_10": "false",
         "is_edit_by_half_budget": "false", "is_solved": "false", "first_edit_bucket_code": "never",
         "is_edits_without_submit": "false"},
        {"ended_code": "call_cap", "first_edit_call_num": "4", "is_edit_by_call_10": "true",
         "is_edit_by_half_budget": "true", "is_solved": "true", "first_edit_bucket_code": "1-10",
         "is_edits_without_submit": "false"},
        {"ended_code": "time_cap", "first_edit_call_num": "25", "is_edit_by_call_10": "false",
         "is_edit_by_half_budget": "false", "is_solved": "false", "first_edit_bucket_code": "21+",
         "is_edits_without_submit": "true"},
    ]
    got = ef.summarize(rows)
    assert got["call_cap"] == {"runs": 2, "no_edit_by_call_10": 1, "no_edit_by_half_budget": 1}
    assert got["time_cap"] == {"runs": 1, "no_edit_by_call_10": 1, "no_edit_by_half_budget": 1}
    assert got["buckets"]["1-10"] == {"runs": 1, "solved": 1}
    assert got["buckets"]["never"] == {"runs": 1, "solved": 0}
    assert got["edits_without_submit"] == 1
