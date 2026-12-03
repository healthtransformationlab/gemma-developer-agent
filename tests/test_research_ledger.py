"""The idea pool judges a change on our runs, and one leaderboard draw decides nothing."""
import csv
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "research_ledger", ROOT / "analysis" / "research_ledger.py"
)
rl = importlib.util.module_from_spec(_spec)
sys.modules["research_ledger"] = rl
_spec.loader.exec_module(rl)

EXPECTED = {
    "leave-tests-out-of-search": "up",
    "restore-earlier-patch": "down",
    "graph-expansion": "no_clear_move",
    "embedding-expansion": "no_clear_move",
    "graph-retrieval-on-93": "no_clear_move",
    "failing-test-report": "no_clear_move",
    "localize-first-prompt": "no_clear_move",
    "our-31b-vs-public-solves": "no_clear_move",
    "edit-fallback-devset-23": "no_clear_move",
    "scratch-and-output-cap": "no_clear_move",
    "e4b-lean-prompt": "one_draw",
    "31b-d2-5m-level": "one_draw",
    "31b-public-submission": "one_draw",
    "31b-e8-36-calls": "one_draw",
    "give-31b-8-minutes": "up",
    "nlp25-small-fixes": "no_clear_move",
    "several-things-rule": "no_clear_move",
    "call-cap-28-to-40": "no_clear_move",
    "kept-repair-policy": "no_clear_move",
    "three-tweaks": "no_clear_move",
    "budget-aware-additions": "untested",
    "pipeline-doctor-on-off": "untested",
    "copyfix-alone": "untested",
    "short-anchors": "untested",
    "single-agent": "no_clear_move",
    "distilled-lora": "untested",
    "e4b-all-stack": "untested",
    "show-existing-tests": "no_clear_move",
    "none-or-empty-guards": "untested",
    "shorter-tool-output": "untested",
    "one-gpu-versus-four": "untested",
    "status-policy": "untested",
    "larger-output-ceiling": "untested",
    "new-file-verification": "untested",
    "forced-test-before-submit": "down",
    "cap-long-answers": "down",
    "owed-baseline-72": "untested",
    "function-ranking-find": "no_clear_move",
    "thinking-budget-2048": "down",
    "calls-36-to-50-hard36": "no_clear_move",
    "from-traces-no-patch-gave-up": "no_clear_move",
    "from-traces-write-refused-outside-workspace": "up",
    "from-traces-command-timeouts": "untested",
    "from-traces-context-wipes": "down",
    "exp025-vs-e8fix-practice": "no_clear_move",
    "restart-after-first-edit": "untested",
    "edit-reliability": "no_clear_move",
    "time-safe-settings": "pending",
    "multi-candidate-patches": "down",
    "by-name-edit": "untested",
    "behavior-locator": "untested",
    "batched-reads": "down",
    "compaction-threshold": "down",
    "failure-derived-prompt": "down",
    "twin-checker": "down",
    "envfix-test-libraries": "no_clear_move",
    "e4b-vote": "no_clear_move",
    "e4b-vote-full": "no_clear_move",
    "e4b-vote-diverse": "no_clear_move",
    "e4b-mobius-max": "no_clear_move",
    "early-first-patch": "untested",
    "answer-length-cap": "down",
    "clean-practice-set": "untested",
    "same-agent-twice": "no_clear_move",
    "import-hint": "down",
    "c31bg-six-minutes": "no_clear_move",
    "screen-reproduce-context": "no_clear_move",
    "lean-context-bundle": "untested",
    "big-fix-plan-route": "down",
    "e4b-compile-check": "down",
    "e4b-retry-on-self-check": "down",
}


def _ideas():
    return rl.load_ideas(ROOT / "analysis" / "ideas.csv")


def _blank(**overrides):
    row = {column: "" for column in rl.COLUMNS}
    row.update(judge_code="ours", outcome_kind_code="leaderboard", is_gpu_run="false",
               is_agent_change="true", is_pinned="false")
    row.update(overrides)
    return row


def test_every_csv_row_has_one_field_per_column():
    with (ROOT / "analysis" / "ideas.csv").open(newline="") as handle:
        rows = list(csv.reader(handle))
    width = len(rows[0])
    assert width == len(rl.COLUMNS)
    bad = [row[0] for row in rows[1:] if len(row) != width]
    assert bad == []
    assert all(idea["is_pinned"] == "false" for idea in _ideas())


def test_every_recorded_idea_has_the_verdict_checked_for_this_pool():
    got = {idea["idea_id"]: rl.verdict(idea) for idea in _ideas()}
    assert got == EXPECTED


def test_one_leaderboard_draw_never_moves_the_needle():
    assert rl.verdict(_blank(score_before_ratio="0.05", score_after_ratio="0.29", draw_count="1")) == "one_draw"
    wide = _blank(score_before_ratio="0.05", score_after_ratio="0.20", draw_count="2")
    assert rl.verdict(wide) == "up"
    two_tasks = _blank(score_before_ratio="0", score_after_ratio=str(2 / 58), draw_count="2")
    assert rl.verdict(two_tasks) == "no_clear_move"
    three_tasks = _blank(score_before_ratio="0", score_after_ratio=str(3 / 58), draw_count="2")
    assert rl.verdict(three_tasks) == "up"
    down = _blank(score_before_ratio="0.20", score_after_ratio="0.05", draw_count="2")
    assert rl.verdict(down) == "down"


def test_someone_elses_draw_stays_out_of_the_verdict():
    row = _blank(judge_code="author", score_before_ratio="0.05", score_after_ratio="0.22",
                 draw_count="2", claimed_direction_code="up")
    assert rl.verdict(row) == "not_ours"
    status = next(idea for idea in _ideas() if idea["idea_id"] == "status-policy")
    assert status["claimed_direction_code"] == "down"
    assert rl.verdict(status) == "untested"
    public = next(idea for idea in _ideas() if idea["idea_id"] == "31b-public-submission")
    assert public["score_after_ratio"] == "0.15"
    assert public["draw_count"] == "1"
    assert rl.verdict(public) == "one_draw"
    assert "58448837" in public["result_text"]


def test_a_paired_test_above_0_05_is_no_clear_move_and_0_016_with_a_direction_is_up():
    assert rl.verdict(_blank(outcome_kind_code="paired_test", paired_p_value="0.05",
                             clear_direction_code="up")) == "up"
    assert rl.verdict(_blank(outcome_kind_code="paired_test", paired_p_value="0.051",
                             clear_direction_code="up")) == "no_clear_move"
    assert rl.verdict(_blank(outcome_kind_code="paired_test", paired_p_value="0.016",
                             clear_direction_code="")) == "untested"


def test_the_verdict_formula_matches_the_branches_and_balances():
    formula = rl.verdict_formula(2)
    assert formula.count("(") == formula.count(")")
    for word in ("not_ours", "untested", "pending", "one_draw", "no_clear_move", "Rules!$B$3", "Rules!$B$4"):
        assert word in formula, word
    queue = rl.queue_formula(2)
    assert queue.endswith(',"")') and queue.count("(") == queue.count(")")


def test_every_public_notebook_idea_is_in_the_pool():
    with (ROOT / "analysis" / "public_notebook_ideas.csv").open(newline="") as handle:
        notebook_ids = [row["idea_id"] for row in csv.DictReader(handle)]
    covered = set()
    for idea in _ideas():
        covered.update(idea["notebook_idea_id"].split())
    missing = [idea_id for idea_id in notebook_ids if idea_id not in covered]
    assert missing == [], missing


def test_the_next_round_is_the_highest_share_and_it_does_not_start():
    engine = [
        idea for idea in _ideas()
        if rl.verdict(idea) == "untested"
        and idea["is_agent_change"] == "true"
        and idea["priority_count"].strip()
    ]
    top = sorted(engine, key=lambda idea: (-int(idea["priority_count"]), idea["idea_id"]))[0]
    nxt = rl.next_round(_ideas(), [])
    assert nxt.idea_id == top["idea_id"]
    if top["is_gpu_run"] == "true":
        assert nxt.blocked_reason == rl.BLOCKED_GPU
        cleared = rl.next_round(_ideas(), [], owner_gpu_yes=True)
        assert cleared.idea_id == top["idea_id"]
        assert cleared.blocked_reason == ""


def test_a_direction_comes_before_the_engine_and_the_newer_one_wins():
    older = {"direction_id": "a", "direction_text": "run the 8 minute pass",
             "rounds_left_count": "2", "idea_id": "give-31b-8-minutes",
             "created_at_ts": "2026-11-18T01:00:00Z"}
    newer = {"direction_id": "b", "direction_text": "try the call cap of 40",
             "rounds_left_count": "3", "idea_id": "call-cap-28-to-40",
             "created_at_ts": "2026-11-18T02:00:00Z"}
    spent = dict(newer, rounds_left_count="0", created_at_ts="2026-11-18T03:00:00Z")
    nxt = rl.next_round(_ideas(), [older, newer, spent])
    assert nxt.idea_id == "call-cap-28-to-40"
    assert nxt.follows == "try the call cap of 40"
    assert nxt.blocked_reason == rl.BLOCKED_GPU
    missing = rl.next_round(_ideas(), [dict(newer, idea_id="not-a-real-idea")])
    assert missing.blocked_reason == rl.UNKNOWN_IDEA


def test_a_pin_jumps_the_queue():
    ideas = _ideas()
    for idea in ideas:
        idea["is_pinned"] = "true" if idea["idea_id"] == "localize-first-prompt" else "false"
    nxt = rl.next_round(ideas, [])
    assert nxt.idea_id == "localize-first-prompt"
    assert nxt.blocked_reason == ""


def test_the_readme_section_is_the_render_and_names_both_needle_directions():
    readme = (ROOT / "README.md").read_text()
    section = rl.render(_ideas(), rl.load_directions(ROOT / "analysis" / "steering.csv"))
    assert rl.START in readme and rl.END in readme
    body = readme.split(rl.START, 1)[1].split(rl.END, 1)[0]
    rendered = section.split(rl.START, 1)[1].split(rl.END, 1)[0]
    assert body.strip() == rendered.strip()
    assert "Leave test code out of the file ranking" in body
    assert "Restore an earlier patch from the same run" in body
    assert "Raise the paid-call cap from 28 to 40" in body
    assert "batched-reads" in body or "Batch file reads" in body
    assert "failure-derived-prompt" in body or "first-wrong-decision" in body
    assert "analysis/steering.csv" in body
    assert "analysis/ideas.xlsx" in readme
    assert "analysis/ideas.html" in body
    assert "Practice 129" in body
    assert "Across task sets" in body


def test_ideas_html_has_four_set_columns_and_hardware_badges():
    html = (ROOT / "analysis" / "ideas.html").read_text(encoding="utf-8")
    assert "Practice 129" in html
    assert "Our 25" in html
    assert "Hard 36" in html
    assert "Leaderboard" in html
    assert "Colab A100" in html or "Kaggle 4xL4" in html
    assert "data-set=" in html
    assert "data-hardware=" in html


def test_the_workbook_verdict_is_a_formula_and_the_up_row_points_at_the_pool():
    from openpyxl import load_workbook
    wb = load_workbook(ROOT / "analysis" / "ideas.xlsx")
    ideas = wb["Ideas"]
    n_header = len(rl.COLUMNS) + 2
    headers = [ideas.cell(1, column).value for column in range(1, n_header + 1)]
    assert headers[headers.index("verdict_code")] == "verdict_code"
    assert headers[headers.index("is_consistent_code")] == "is_consistent_code"
    assert "Cross-set" in wb.sheetnames
    cross = wb["Cross-set"]
    cross_headers = [cross.cell(1, c).value for c in range(1, 10)]
    assert cross_headers[:7] == [
        "group", "idea_id", "idea_text", "Practice 129", "Our 25", "Hard 36", "Leaderboard",
    ]
    verdict_column = headers.index("verdict_code") + 1
    found = False
    for row_number in range(2, ideas.max_row + 1):
        if ideas.cell(row_number, 1).value == "leave-tests-out-of-search":
            found = True
            formula = ideas.cell(row_number, verdict_column).value
            assert formula.startswith("=") and "Rules!$B$3" in formula
            assert ideas.cell(row_number, headers.index("paired_p_value") + 1).value == 0.016
        if ideas.cell(row_number, 1).value == "31b-public-submission":
            assert ideas.cell(row_number, headers.index("score_after_ratio") + 1).value == 0.15
    assert found
    up = wb["Up"]
    assert up["A2"].value.startswith("=Ideas!A")
    assert "no longer" in up["G2"].value or "this row moved" in up["G2"].value
    assert str(wb["Summary"]["B4"].value).startswith(f"=COUNTIF(Ideas!{rl.VERDICT_COL}:{rl.VERDICT_COL}")
    formulas = " ".join(str(cell.value) for row in wb["Summary"].iter_rows() for cell in row)
    assert "_xlfn.MINIFS" in formulas


def test_the_exp025_comparison_is_recorded_as_no_clear_move_and_is_off_the_queue():
    """Issue #84: chunks 2 and 3 paired against e8-fix; no gain, not adopted; direction removed."""
    by_id = {idea["idea_id"]: idea for idea in _ideas()}
    idea = by_id["exp025-vs-e8fix-practice"]
    assert idea["outcome_kind_code"] == "paired_test"
    assert idea["paired_p_value"] == "0.5"
    assert idea["clear_direction_code"] == "no_clear_move"
    assert rl.verdict(idea) == "no_clear_move"
    assert "gained 0 and lost 2" in idea["result_text"]
    assert "fastapi_9753" in idea["result_text"] and "rich_3052" in idea["result_text"]
    directions = rl.load_directions(ROOT / "analysis" / "steering.csv")
    assert all(row["direction_id"] != "exp025-vs-e8fix-practice" for row in directions)
    nxt = rl.next_round(_ideas(), directions)
    assert nxt.idea_id != "exp025-vs-e8fix-practice"


def test_the_next_round_with_steering_names_the_lean_bundle():
    """Issue #132: after findings 21-23 failed their checks, --next follows the context-discipline bundle."""
    directions = rl.load_directions(ROOT / "analysis" / "steering.csv")
    nxt = rl.next_round(_ideas(), directions)
    assert nxt.idea_id == "lean-context-bundle"
    assert "31B-lean" in nxt.follows
    engine = sorted(
        [
            idea
            for idea in _ideas()
            if rl.verdict(idea) == "untested"
            and idea["is_agent_change"] == "true"
            and idea["priority_count"].strip()
        ],
        key=lambda idea: (-int(idea["priority_count"]), idea["idea_id"]),
    )
    # Issue #129: rule version 2 failed its check (finding 22), so failure-derived-prompt left the queue.
    assert engine[0]["idea_id"] == "lean-context-bundle"  # #132: priority 100, above command timeouts
    assert "failure-derived-prompt" not in [idea["idea_id"] for idea in engine]
    assert (ROOT / "docs" / "adr" / "0003-final-31b-entry-must-finish-twice.md").is_file()


def test_the_notebooks_read_line_names_both_readings():
    assert "November 18, 2026" in rl.NOTEBOOKS_READ and "November 21, 2026" in rl.NOTEBOOKS_READ
