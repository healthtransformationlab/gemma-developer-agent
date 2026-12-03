"""Spec 001 US3 (#181): scouted leads reach ResearchForge's steering (as proposals) and the daily brief."""
import csv
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "analysis"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "analysis" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


scout = _load("idea_scout")
brief = _load("daily_brief")

NB_COLUMNS = scout.NOTEBOOK_COLUMNS


def _write(path, columns, rows):
    with path.open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows([{c: r.get(c, "") for c in columns} for r in rows])


def _nb(ref, **kw):
    row = {"notebook_ref": ref, "version_num": "20261126120000", "last_run_ts": "2026-11-26T12:00:00Z",
           "model_code": "e4b", "max_tool_calls_count": "28", "max_time_minutes": "8", "thinking_budget_count": "4096",
           "temperature_ratio": "0.2", "prompt_sha256": "ab" * 32, "claimed_score_text": "", "claimed_score_ratio": "",
           "licence_name": "", "is_new_config": "false", "is_above_our_best": "false", "is_compiled": "",
           "extract_reason_text": "", "read_at_ts": "2026-11-26T23:19:31Z"}
    row.update(kw)
    return row


def _files(tmp_path, rows):
    nb = tmp_path / "scouted_notebooks.csv"
    _write(nb, NB_COLUMNS, rows)
    steering = tmp_path / "steering.csv"
    steering.write_text("direction_id,direction_text,rounds_left_count,idea_id,created_at_ts\n"
                        "lean-context-bundle,Context discipline bundle,1,lean-context-bundle,2026-11-23T03:40:00Z\n")
    return nb, steering, tmp_path / "scout_leads.csv"


ROWS = [
    _nb("a/claims-more", claimed_score_text="LB 0.10", claimed_score_ratio="0.1", is_above_our_best="true",
        is_new_config="true"),
    _nb("b/new-compiled", is_new_config="true", is_compiled="true", temperature_ratio="1.0"),
    _nb("c/new-not-compiled", is_new_config="true", is_compiled="", temperature_ratio="0.7"),
    _nb("d/old-config"),
]


def test_promote_takes_claims_above_best_and_compiled_new_configs_once(tmp_path):
    nb, steering, leads = _files(tmp_path, ROWS)
    added = scout.promote(nb, steering, leads, now="2026-11-27T00:00:00Z")
    assert sorted(r["lead_id"] for r in added) == ["scout-a-claims-more", "scout-b-new-compiled"]
    assert scout.promote(nb, steering, leads, now="2026-11-28T00:00:00Z") == [], "a second run adds nothing"
    rows = list(csv.DictReader(leads.open()))
    assert [r["lead_id"] for r in rows] == ["scout-a-claims-more", "scout-b-new-compiled"]
    assert rows[0]["source_url"] == "https://www.kaggle.com/code/a/claims-more"
    assert rows[0]["claimed_score_ratio"] == "0.1" and rows[0]["lead_state_code"] == "proposed"
    assert "28 calls" in rows[0]["settings_text"] and "thinking 4096" in rows[0]["settings_text"]


def test_a_promoted_direction_is_proposed_and_never_becomes_the_next_round(tmp_path):
    nb, steering, leads = _files(tmp_path, ROWS)
    scout.promote(nb, steering, leads, now="2026-11-27T00:00:00Z")
    directions = list(csv.DictReader(steering.open()))
    scouted = [d for d in directions if d["direction_id"].startswith("scout-")]
    assert len(scouted) == 2 and all(d["rounds_left_count"] == "0" for d in scouted)
    assert directions[0]["direction_id"] == "lean-context-bundle", "existing rows keep their order"
    import research_ledger as rl   # imported, not loaded by path: its dataclasses need the module registered
    assert rl.next_round([], directions).idea_id == "lean-context-bundle"


def test_dry_run_writes_nothing(tmp_path):
    nb, steering, leads = _files(tmp_path, ROWS)
    before = steering.read_text()
    assert len(scout.promote(nb, steering, leads, now="2026-11-27T00:00:00Z", dry_run=True)) == 2
    assert steering.read_text() == before and not leads.exists()


def test_the_scout_line_compares_each_board_with_its_last_reading_and_names_new_leads():
    lines = [
        {"board_code": "small", "read_at_ts": "2026-11-25T23:54:00Z", "top_score_ratio": "0.12", "top_team_count": "2",
         "line_10pct_score_ratio": "0.08", "our_score_ratio": "0.05", "our_rank_num": "892", "team_count": "1515"},
        {"board_code": "small", "read_at_ts": "2026-11-26T23:54:00Z", "top_score_ratio": "0.14", "top_team_count": "1",
         "line_10pct_score_ratio": "0.08", "our_score_ratio": "0.06", "our_rank_num": "700", "team_count": "1530"},
        {"board_code": "main", "read_at_ts": "2026-11-26T23:19:31Z", "top_score_ratio": "0.24", "top_team_count": "19",
         "line_10pct_score_ratio": "0.2", "our_score_ratio": "0.17", "our_rank_num": "3166", "team_count": "6880"},
    ]
    leads = [{"lead_id": "scout-a-claims-more", "notebook_ref": "a/claims-more", "model_code": "e4b",
              "claimed_score_ratio": "0.1", "promoted_at_ts": "2026-11-27T00:00:00Z", "lead_state_code": "proposed"}]
    text = brief.scout_line(lines, leads, now="2026-11-27T07:00:00Z")
    assert "small top 0.14 (was 0.12)" in text and "us 0.06 #700 (was 0.05 #892)" in text
    assert "main top 0.24" in text and "line 0.20" in text and "(was" not in text.split("main", 1)[1].split(";")[0]
    assert "1 new lead: a/claims-more (e4b, claims 0.10)" in text
    assert brief.scout_line([], [], now="2026-11-27T07:00:00Z") == "Scout: no readings yet."


# #188: reflag re-applies the claim checks to stored rows; promote follows them.
LINES = [{"board_code": "small", "read_at_ts": "2026-11-26T23:19:31Z", "top_score_ratio": "0.12"},
         {"board_code": "main", "read_at_ts": "2026-11-26T23:19:31Z", "top_score_ratio": "0.24"}]
LINE_COLUMNS = ["board_code", "read_at_ts", "top_score_ratio"]
SETTINGS = {"our_best_ratio": {"e4b": 0.08, "e2b": 0.08, "31b": 0.17}}
STORED = [
    _nb("n/e4b-quotes-the-board", claimed_score_text="LB 0.29", claimed_score_ratio="0.29", is_above_our_best="true",
        is_new_config="true", is_compiled="true"),
    _nb("p/subset-score", model_code="unknown", claimed_score_text="leaderboard score was 0.41",
        claimed_score_ratio="0.41", is_above_our_best="true", max_tool_calls_count="", max_time_minutes="",
        thinking_budget_count="", temperature_ratio="", prompt_sha256=""),
    _nb("m/real-31b", model_code="31b", claimed_score_text="LB 0.22", claimed_score_ratio="0.22",
        is_above_our_best="true", is_new_config="true"),
]


def _stored(tmp_path, lines=LINES):
    nb, steering, leads = _files(tmp_path, STORED)
    line = tmp_path / "leaderboard_line.csv"
    _write(line, LINE_COLUMNS, lines)
    return nb, steering, leads, line


def test_reflag_clears_claims_above_the_boards_top_and_is_idempotent(tmp_path):
    nb, _, _, line = _stored(tmp_path)
    changed = scout.reflag(SETTINGS, nb, line)
    assert sorted(changed) == ["n/e4b-quotes-the-board", "p/subset-score"]
    rows = {r["notebook_ref"]: r for r in csv.DictReader(nb.open())}
    assert rows["n/e4b-quotes-the-board"]["claimed_score_ratio"] == ""
    assert rows["n/e4b-quotes-the-board"]["is_above_our_best"] == "false"
    assert rows["n/e4b-quotes-the-board"]["claimed_score_text"] == "LB 0.29"
    assert rows["n/e4b-quotes-the-board"]["is_new_config"] == "true", "reflag touches only the claim flags"
    assert rows["m/real-31b"]["claimed_score_ratio"] == "0.22"
    assert scout.reflag(SETTINGS, nb, line) == []


def test_reflag_restores_a_claim_once_the_board_reaches_it(tmp_path):
    nb, _, _, line = _stored(tmp_path)
    scout.reflag(SETTINGS, nb, line)
    _write(line, LINE_COLUMNS, LINES + [{"board_code": "main", "read_at_ts": "2026-11-28T15:23:00Z",
                                          "top_score_ratio": "0.45"}])
    scout.reflag(SETTINGS, nb, line)
    rows = {r["notebook_ref"]: r for r in csv.DictReader(nb.open())}
    assert rows["p/subset-score"]["claimed_score_ratio"] == "0.41"


def test_promote_withdraws_a_lead_that_no_longer_qualifies_and_updates_claims(tmp_path):
    nb, steering, leads, line = _stored(tmp_path)
    scout.promote(nb, steering, leads, now="2026-11-27T00:00:00Z")
    scout.reflag(SETTINGS, nb, line)
    scout.promote(nb, steering, leads, now="2026-11-27T01:00:00Z")
    by = {r["lead_id"]: r for r in csv.DictReader(leads.open())}
    assert by["scout-p-subset-score"]["lead_state_code"] == "withdrawn"
    assert by["scout-n-e4b-quotes-the-board"]["lead_state_code"] == "proposed", "still a compiled new config"
    assert by["scout-n-e4b-quotes-the-board"]["claimed_score_ratio"] == ""
    assert by["scout-m-real-31b"]["claimed_score_ratio"] == "0.22"
