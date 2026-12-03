"""#168: the numbers finding 28 quotes from the E4B-vote development run (devset-e4b-vote3), graded on CPU with the
competition's own verify_task for each attempt's printed diff and for the patch the vote would have picked."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROWS = list(csv.DictReader((ROOT / "analysis" / "e4b_vote_dev_run.csv").open()))


def count(col):
    return sum(r[col] == "true" for r in ROWS)


def test_the_run_has_the_23_development_tasks_once_each():
    ids = [r["instance_id"] for r in ROWS]
    assert len(ids) == 23 and len(set(ids)) == 23


def test_the_vote_adds_nothing_over_the_submitted_patch():
    assert count("is_submitted_resolved") == 4
    assert count("is_vote_pick_resolved") == 3
    solved_by_any = {r["instance_id"] for r in ROWS
                     if "true" in (r["is_attempt1_resolved"], r["is_attempt2_resolved"], r["is_attempt3_resolved"])}
    submitted = {r["instance_id"] for r in ROWS if r["is_submitted_resolved"] == "true"}
    assert solved_by_any <= submitted, "no attempt solved a task the submitted patch missed"
    assert all(r["is_vote_pick_resolved"] == "true" for r in ROWS if r["instance_id"] in solved_by_any)


def test_the_vote_ran_in_16_of_23_and_the_mean_time_was_299_seconds():
    assert count("is_vote_run") == 16
    assert round(sum(float(r["agent_seconds"]) for r in ROWS) / len(ROWS)) == 299
