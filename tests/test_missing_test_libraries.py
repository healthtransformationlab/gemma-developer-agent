"""#164: 21 practice tasks can't pass because the grader lacks two test libraries; the env-fix skill can't change that."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROWS = list(csv.DictReader(open(ROOT / "analysis" / "missing_test_library_tasks.csv")))


def test_the_21_tasks_were_never_solved_and_their_reference_fix_never_passes():
    assert len(ROWS) == 21 and len({r["instance_id"] for r in ROWS}) == 21
    assert all(r["instance_id"].startswith("fastapi_") for r in ROWS)
    assert all(set(r["missing_module_name"].split()) <= {"inline_snapshot", "dirty_equals"} for r in ROWS)
    assert sum(int(r["task_run_count"]) for r in ROWS) == 142
    assert sum(int(r["solved_run_count"]) for r in ROWS) == 0
    assert {r["is_reference_pass"] for r in ROWS} == {"false"}


def test_finding_2_names_the_cause_and_links_the_table():
    text = (ROOT / "docs" / "findings.md").read_text()
    head = next(line for line in text.splitlines() if line.startswith("**2."))
    body = text.split(head, 1)[1].split("\n**12.", 1)[0]
    for needed in ("inline_snapshot", "dirty_equals", "21 of", "missing_test_library_tasks.csv", "#164"):
        assert needed in body, f"finding 2 states {needed}"


def test_the_env_fix_idea_is_recorded_as_ruled_out():
    ideas = {r["idea_id"]: r for r in csv.DictReader(open(ROOT / "analysis" / "ideas.csv"))}
    idea = ideas["envfix-test-libraries"]
    assert idea["outcome_kind_code"] == "trace_count" and idea["clear_direction_code"] == "no_clear_move"
    assert "gemma4-envfix-020x3" in idea["source_url"]
    notebook = {r["idea_id"]: r for r in csv.DictReader(open(ROOT / "analysis" / "public_notebook_ideas.csv"))}
    assert idea["notebook_idea_id"] in notebook
