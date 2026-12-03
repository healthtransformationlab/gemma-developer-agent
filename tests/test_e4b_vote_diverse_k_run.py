"""#172: the numbers finding 28 quotes from the E4B-vote-diverse Kaggle run (devset-e4b-vote-diverse-k), with each
attempt graded on CPU by the competition's verify_task."""
import csv
from pathlib import Path

ROWS = list(csv.DictReader((Path(__file__).resolve().parents[1] / "analysis" / "e4b_vote_diverse_k_run.csv").open()))
CORE = {"fastapi_14301", "fastapi_14463", "fastapi_14492", "rich_3905"}


def yes(r, col):
    return r[col] == "true"


def test_it_solved_the_stable_core_and_a_perfect_pick_adds_nothing():
    assert len(ROWS) == 23
    assert {r["instance_id"] for r in ROWS if yes(r, "is_submitted_resolved")} == CORE
    assert {r["instance_id"] for r in ROWS if any(yes(r, f"is_attempt{n}_resolved") for n in (1, 2, 3))} <= CORE


def test_the_vote_ran_in_21_and_the_mean_time_was_306_seconds():
    assert sum(yes(r, "is_vote_run") for r in ROWS) == 21
    assert round(sum(float(r["agent_seconds"]) for r in ROWS) / len(ROWS)) == 306
    assert [sum(int(r["attempt_count"]) == n for r in ROWS) for n in (1, 2, 3)] == [8, 6, 9]
