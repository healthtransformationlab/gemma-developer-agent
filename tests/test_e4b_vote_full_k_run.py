"""#170: the numbers finding 28 quotes from the E4B-vote-full Kaggle run (devset-e4b-vote-full-k), cut by Kaggle at 45
minutes after 8 tasks (health-transformation-lab-nlp #975), with each attempt graded on CPU by verify_task."""
import csv
from pathlib import Path

ROWS = list(csv.DictReader((Path(__file__).resolve().parents[1] / "analysis" / "e4b_vote_full_k_run.csv").open()))


def yes(r, col):
    return r[col] == "true"


def test_the_run_finished_8_tasks_and_solved_2():
    assert len(ROWS) == 8 and sum(yes(r, "is_submitted_resolved") for r in ROWS) == 2


def test_a_perfect_pick_solves_3_but_the_vote_picks_2():
    best = [r["instance_id"] for r in ROWS if any(yes(r, f"is_attempt{n}_resolved") for n in (1, 2, 3))]
    assert len(best) == 3 and "fastapi_14492" in best
    lost = next(r for r in ROWS if r["instance_id"] == "fastapi_14492")
    assert yes(lost, "is_attempt2_resolved") and lost["is_vote_pick_resolved"] == "false" and lost["vote_pick_num"] == "1"


def test_the_vote_ran_in_6_of_8_and_the_mean_time_was_261_seconds():
    assert sum(yes(r, "is_vote_run") for r in ROWS) == 6
    assert round(sum(float(r["agent_seconds"]) for r in ROWS) / len(ROWS)) == 261
