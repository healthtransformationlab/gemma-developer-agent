"""The idea scout reads both leaderboards and new public notebooks (spec 001 US1, #179).

Every test runs on recorded fixtures (`tests/fixtures/scout/`) through a fake Kaggle client: no network call.
"""
import csv
import hashlib
import importlib.util
import json
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "scout"
KAWH = FIXTURES / "nb_kawh1111_g4-e4b-v3b" / "g4-e4b-v3b.ipynb"
ROBINA = (FIXTURES / "nb_robinamirbahar_gemma-4-e4b-loop-breaker-developer-agent"
          / "gemma-4-e4b-loop-breaker-developer-agent.ipynb")
# Computed once by slicing each notebook's text by hand, not by the module under test.
KAWH_PROMPT_SHA256 = "37dbbed1a80113851abae5166b48b9205e6929c05d46682d06c64ad607190345"
ROBINA_PROMPT_SHA256 = "7d103a7668058ada7e3a71f1818ba02994cde253167ed2c8cf6be8bf946145fd"


def _load():
    spec = importlib.util.spec_from_file_location("idea_scout", ROOT / "analysis" / "idea_scout.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["idea_scout"] = module
    spec.loader.exec_module(module)
    return module


isc = _load()

SETTINGS = {
    "competition_slug": "gemma-4-developer-agent",
    "small_board_notebook_ref": "ryanholbrook/gemma-4-developer-agent-small-model-leaderboard",
    "our_team_name": "jcblearning",
    "our_best_ratio": {"e4b": 0.08, "e2b": 0.08, "31b": 0.17},
    "kernel_list_page_size": 100,
    "max_list_pages": 10,
    "first_scan_days": 7,
}
OUR_BEST = SETTINGS["our_best_ratio"]


# --- claims -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("This config scored 0.08 on the board.", 0.08),
    ("LB 0.10", 0.10),
    ("**LB: 0.11**", 0.11),
    ("v3 got 0.12 public", 0.12),
    ("Public score 0.10 (v4)", 0.10),
    ("leaderboard 0.10", 0.10),
    ("Gemma 4 E4B | LB=0.09", 0.09),
    ("scored 0.05, then LB 0.07 on a rerun", 0.07),
])
def test_parse_claimed_score_takes_cued_numbers(text, expected):
    assert isc.parse_claimed_score(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", [
    "temperature: 0.2\ntop_p: 0.95",
    "0.08",
    "every structural experiment since then scored lower (0.01-0.06)",
    "thinking_budget: 4096 and max_time_minutes: 8",
    "LB 1.7 is not a resolve rate",
    "",
])
def test_parse_claimed_score_ignores_numbers_without_a_cue(text):
    assert isc.parse_claimed_score(text) is None


# --- settings from both notebook patterns --------------------------------------------------------------------------

def test_extract_settings_reads_the_embedded_files_json():
    s = isc.extract_settings(KAWH.read_text(encoding="utf-8"))
    assert s["model_code"] == "e4b"
    assert s["max_tool_calls_count"] == 28
    assert s["max_time_minutes"] == 8
    assert s["thinking_budget_count"] == 4096
    assert s["temperature_ratio"] == pytest.approx(0.2)
    assert s["prompt_sha256"] == KAWH_PROMPT_SHA256


def test_extract_settings_reads_write_text_calls():
    s = isc.extract_settings(json.loads(ROBINA.read_text(encoding="utf-8")))
    assert s["model_code"] == "e4b"  # agent.yaml is an f-string: model: {MODEL_NAME}
    assert s["max_tool_calls_count"] == 24
    assert s["max_time_minutes"] == 8
    assert s["thinking_budget_count"] == 2048
    assert s["temperature_ratio"] == pytest.approx(0.2)
    assert s["prompt_sha256"] == ROBINA_PROMPT_SHA256  # written from a SYSTEM_PROMPT variable


def test_extract_settings_ignores_yaml_tags_other_code_adds_to_the_safe_loader(monkeypatch):
    # Other tests register `!include` on yaml.SafeLoader itself; the scout's reading must not change with them.
    monkeypatch.setattr(yaml.SafeLoader, "yaml_constructors",
                        {**yaml.SafeLoader.yaml_constructors, "!include": lambda l, n: l.construct_scalar(n)})
    assert isc.extract_settings(KAWH.read_text(encoding="utf-8"))["prompt_sha256"] == KAWH_PROMPT_SHA256


def test_extract_settings_marks_an_unreadable_notebook_unknown():
    nb = {"cells": [{"cell_type": "code", "source": ["print('no submission files here')\n"]}]}
    s = isc.extract_settings(nb)
    assert s["model_code"] == "unknown"
    assert s["max_tool_calls_count"] is None
    assert s["thinking_budget_count"] is None
    assert s["temperature_ratio"] is None
    assert s["prompt_sha256"] == ""
    assert s["extract_reason_text"]


def test_extract_settings_reads_code_without_running_it(tmp_path):
    marker = tmp_path / "ran.txt"
    code = f"open({str(marker)!r}, 'w').write('x')\n!pip install something\n"
    s = isc.extract_settings({"cells": [{"cell_type": "code", "source": code}]})
    assert not marker.exists()
    assert s["model_code"] == "unknown"


def test_licence_is_read_only_when_stated():
    assert isc.licence_name({}, "Released under the Apache 2.0 license.") == "Apache-2.0"
    assert isc.licence_name({"license": "MIT"}, "") == "MIT"
    assert isc.licence_name({}, "no licence words here") == ""


# --- flags ---------------------------------------------------------------------------------------------------------

def _row(**kw):
    base = {"notebook_ref": "a/b", "version_num": "1", "model_code": "e4b", "max_tool_calls_count": "28",
            "max_time_minutes": "8", "thinking_budget_count": "4096", "temperature_ratio": "0.2",
            "prompt_sha256": KAWH_PROMPT_SHA256, "claimed_score_ratio": ""}
    base.update(kw)
    return base


def test_new_config_flag_compares_settings_and_prompt_with_known_rows():
    known = [_row(notebook_ref="x/known")]
    same, other_prompt, other_budget, unread = isc.set_flags(
        [_row(notebook_ref="y/same"),
         _row(notebook_ref="y/prompt", prompt_sha256=ROBINA_PROMPT_SHA256),
         _row(notebook_ref="y/budget", max_tool_calls_count="24"),
         _row(notebook_ref="y/unread", model_code="unknown", max_tool_calls_count="", max_time_minutes="",
              thinking_budget_count="", temperature_ratio="", prompt_sha256="")],
        known, OUR_BEST)
    assert same["is_new_config"] == "false"
    assert other_prompt["is_new_config"] == "true"
    assert other_budget["is_new_config"] == "true"
    assert unread["is_new_config"] == ""  # unknown, not new


def test_new_config_flag_counts_earlier_rows_of_the_same_scan():
    first, second = isc.set_flags([_row(notebook_ref="y/one"), _row(notebook_ref="y/two")], [], OUR_BEST)
    assert first["is_new_config"] == "true"
    assert second["is_new_config"] == "false"


@pytest.mark.parametrize("model, claim, expected", [
    ("e4b", "0.10", "true"),
    ("e4b", "0.08", "false"),  # equal is not above
    ("e2b", "0.09", "true"),
    ("31b", "0.12", "false"),
    ("31b", "0.20", "true"),
    ("e4b", "", "false"),  # no claim
    ("unknown", "0.25", "true"),  # above every model's best
    ("unknown", "0.10", ""),  # above E4B's, not 31B's: can't tell
    ("unknown", "0.05", "false"),
])
def test_above_our_best_flag_per_model(model, claim, expected):
    (row,) = isc.set_flags([_row(model_code=model, claimed_score_ratio=claim)], [], OUR_BEST)
    assert row["is_above_our_best"] == expected


# --- the top-10% line ----------------------------------------------------------------------------------------------

def test_line_10pct_is_the_score_at_rank_ceil_teams_over_ten():
    rows = [{"score_ratio": s} for s in [0.05, 0.3, 0.2, 0.1, 0.25] + [0.01] * 20]  # 25 teams: rank 3
    assert isc.line_10pct(rows) == pytest.approx(0.2)
    assert isc.line_10pct([0.5] * 610 + [0.2] + [0.1] * 5496) == pytest.approx(0.2)  # 6,107 teams: rank 611
    assert isc.line_10pct([0.4]) == pytest.approx(0.4)
    with pytest.raises(ValueError):
        isc.line_10pct([])


# --- the scan, with a fake client ----------------------------------------------------------------------------------

class FakeClient:
    """Writes the recorded downloads where the real CLI would, and records each call."""

    NOTEBOOKS = {
        "kawh1111/g4-e4b-v3b": KAWH.parent,
        "robinamirbahar/gemma-4-e4b-loop-breaker-developer-agent": ROBINA.parent,
    }

    def __init__(self, main_stamp="2026-11-26T23:08:15", main_csv=FIXTURES / "main_board.csv"):
        self.calls = []
        self.dests = []
        self.main_stamp = main_stamp
        self.main_csv = main_csv

    def check(self):
        self.calls.append(("check",))

    def small_board(self, ref, dest):
        self.calls.append(("small_board", ref))
        self.dests.append(Path(dest))
        shutil.copy(FIXTURES / "small_board" / "leaderboard.csv", Path(dest) / "leaderboard.csv")
        shutil.copy(FIXTURES / "small_board" / "small_model_leaderboard_log.txt",
                    Path(dest) / "gemma-4-developer-agent-small-model-leaderboard.log")

    def main_board(self, competition, dest):
        self.calls.append(("main_board", competition))
        self.dests.append(Path(dest))
        with zipfile.ZipFile(Path(dest) / f"{competition}.zip", "w") as zf:
            zf.write(self.main_csv, f"{competition}-publicleaderboard-{self.main_stamp}.csv")

    def list_notebooks(self, competition, page, page_size):
        self.calls.append(("list_notebooks", page))
        text = (FIXTURES / "kernel_list.csv").read_text(encoding="utf-8")
        return text if page == 1 else text.splitlines()[0] + "\n"

    def pull_notebook(self, ref, dest):
        self.calls.append(("pull_notebook", ref))
        self.dests.append(Path(dest))
        for f in self.NOTEBOOKS[ref].iterdir():
            shutil.copy(f, Path(dest) / f.name)


def _scan(tmp_path, client, **kw):
    return isc.scan(client=client, settings=SETTINGS, line_path=tmp_path / "leaderboard_line.csv",
                    notebooks_path=tmp_path / "scouted_notebooks.csv",
                    now=datetime(2026, 11, 26, 23, 30, tzinfo=timezone.utc), **kw)


def _read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_scan_records_both_boards_and_new_notebooks(tmp_path):
    client = FakeClient()
    _scan(tmp_path, client, since="2026-11-20T00:00:00Z")
    lines = {r["board_code"]: r for r in _read(tmp_path / "leaderboard_line.csv")}
    assert list(_read(tmp_path / "leaderboard_line.csv")[0]) == isc.LINE_COLUMNS
    assert lines["small"] == {
        "board_code": "small", "read_at_ts": "2026-11-25T23:54:00Z", "top_score_ratio": "0.12",
        "top_team_count": "2", "line_10pct_score_ratio": "0.1", "our_score_ratio": "0.05",
        "our_rank_num": "892", "team_count": "40"}
    assert lines["main"] == {  # read at the time the download names
        "board_code": "main", "read_at_ts": "2026-11-26T23:08:15Z", "top_score_ratio": "0.24",
        "top_team_count": "2", "line_10pct_score_ratio": "0.22", "our_score_ratio": "0.17",
        "our_rank_num": "15", "team_count": "25"}

    rows = {r["notebook_ref"]: r for r in _read(tmp_path / "scouted_notebooks.csv")}
    assert set(rows) == set(FakeClient.NOTEBOOKS)  # the third listed notebook ran before --since
    assert list(_read(tmp_path / "scouted_notebooks.csv")[0]) == isc.NOTEBOOK_COLUMNS
    kawh = rows["kawh1111/g4-e4b-v3b"]
    assert kawh["version_num"] == "20261124020014"
    assert kawh["last_run_ts"] == "2026-11-24T02:00:14Z"
    assert (kawh["model_code"], kawh["max_tool_calls_count"], kawh["max_time_minutes"],
            kawh["thinking_budget_count"], kawh["temperature_ratio"]) == ("e4b", "28", "8", "4096", "0.2")
    assert kawh["prompt_sha256"] == KAWH_PROMPT_SHA256
    assert kawh["claimed_score_text"] == "scored 0.08"
    assert kawh["claimed_score_ratio"] == "0.08"
    assert kawh["is_new_config"] == "true"
    assert kawh["is_above_our_best"] == "false"
    assert kawh["read_at_ts"] == "2026-11-26T23:30:00Z"
    robina = rows["robinamirbahar/gemma-4-e4b-loop-breaker-developer-agent"]
    assert (robina["max_tool_calls_count"], robina["thinking_budget_count"]) == ("24", "2048")
    assert robina["claimed_score_ratio"] == ""
    assert robina["is_new_config"] == "true"
    assert robina["is_above_our_best"] == "false"
    assert all(d.name.startswith("untrusted_") for d in client.dests)


def test_a_second_scan_adds_nothing(tmp_path):
    _scan(tmp_path, FakeClient(), since="2026-11-20T00:00:00Z")
    first = ((tmp_path / "leaderboard_line.csv").read_bytes(), (tmp_path / "scouted_notebooks.csv").read_bytes())
    again = FakeClient()
    _scan(tmp_path, again)  # since defaults to the newest notebook already recorded
    assert ((tmp_path / "leaderboard_line.csv").read_bytes(),
            (tmp_path / "scouted_notebooks.csv").read_bytes()) == first
    assert not [c for c in again.calls if c[0] == "pull_notebook"]


def test_a_later_reading_of_an_unchanged_board_adds_nothing(tmp_path):
    _scan(tmp_path, FakeClient(), since="2026-11-20T00:00:00Z")
    before = (tmp_path / "leaderboard_line.csv").read_bytes()
    _scan(tmp_path, FakeClient(main_stamp="2026-11-27T09:00:00"))
    assert (tmp_path / "leaderboard_line.csv").read_bytes() == before


def test_a_changed_board_adds_a_reading(tmp_path):
    _scan(tmp_path, FakeClient(), since="2026-11-20T00:00:00Z")
    grown = tmp_path / "main_board_grown.csv"
    text = (FIXTURES / "main_board.csv").read_text(encoding="utf-8")
    grown.write_text(text + '26,17000026,"synthetic team 26","2026-11-25 10:00:00",0.01,1,"user26"\n',
                     encoding="utf-8")  # a late-scored entry: its submission date is older than the board's newest
    _scan(tmp_path, FakeClient(main_stamp="2026-11-27T09:00:00", main_csv=grown))
    mains = [r for r in _read(tmp_path / "leaderboard_line.csv") if r["board_code"] == "main"]
    assert [(r["read_at_ts"], r["team_count"]) for r in mains] == [("2026-11-26T23:08:15Z", "25"),
                                                                   ("2026-11-27T09:00:00Z", "26")]


def test_dry_run_writes_nothing(tmp_path):
    summary = _scan(tmp_path, FakeClient(), since="2026-11-20T00:00:00Z", dry_run=True)
    assert not (tmp_path / "leaderboard_line.csv").exists()
    assert not (tmp_path / "scouted_notebooks.csv").exists()
    assert len(summary["new_notebook_rows"]) == 2


# --- settings checked first ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("token", [None, "", "   "])
def test_a_missing_token_stops_at_once(monkeypatch, tmp_path, token):
    if token is None:
        monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)
    else:
        monkeypatch.setenv("KAGGLE_API_TOKEN", token)
    monkeypatch.setattr(isc, "LINE_PATH", tmp_path / "leaderboard_line.csv")
    monkeypatch.setattr(isc, "NOTEBOOKS_PATH", tmp_path / "scouted_notebooks.csv")

    def no_call(*args, **kwargs):
        raise AssertionError("a Kaggle call was made before the token was checked")

    monkeypatch.setattr(isc.subprocess, "run", no_call)
    with pytest.raises(SystemExit) as stop:
        isc.main(["scan"])
    assert "KAGGLE_API_TOKEN" in str(stop.value)
    assert not list(tmp_path.iterdir())


def test_committed_settings_name_our_best_per_model():
    settings = isc.load_settings(isc.SETTINGS_PATH)
    assert settings["our_best_ratio"] == {"e4b": 0.08, "e2b": 0.08, "31b": 0.17}
    assert settings["our_team_name"] == "jcblearning"
    assert settings["small_board_notebook_ref"] == "ryanholbrook/gemma-4-developer-agent-small-model-leaderboard"
    assert settings["competition_slug"] == "gemma-4-developer-agent"


# --- #188: two more write styles, and other teams' scores --------------------------------------------------------

def _nb(*cells):
    return {"cells": [{"cell_type": "code", "source": c, "outputs": []} for c in cells], "metadata": {}}


def test_extract_settings_reads_dict_subscript_writes_and_a_later_replace():
    nb = _nb(
        "files = {}\n"
        "MODEL = 'gemma-4-e4b-it'\n"
        "files['agent.yaml'] = 'name: a\\nmodel: gemma-4-e4b-it\\ninstruction: !include prompts/system.md\\n'\n"
        "files['configs/sampling.yaml'] = 'temperature: 0.2\\nthinking_config:\\n  thinking_budget: 4096\\n'\n"
        "files['eval_config.yaml'] = 'evaluation:\\n  max_tool_calls: 40\\n  max_time_minutes: 8\\n'\n"
        "files['prompts/system.md'] = 'Fix it.'\n",
        "if True:\n"
        "    files['agent.yaml'] = files['agent.yaml'].replace('model: ' + MODEL, 'model: ' + MODEL + chr(10) + 'adapter: a', 1)\n",
    )
    assert "adapter: a" in isc.extract_files(nb)["agent.yaml"]
    s = isc.extract_settings(nb)
    assert s["model_code"] == "e4b" and s["extract_reason_text"] == ""
    assert (s["max_tool_calls_count"], s["max_time_minutes"], s["thinking_budget_count"]) == (40, 8, 4096)
    assert s["temperature_ratio"] == pytest.approx(0.2)
    assert s["prompt_sha256"] == hashlib.sha256(b"Fix it.").hexdigest()


def test_extract_settings_reads_a_write_helper():
    nb = _nb(
        "def write(rel_path, text):\n    (OUT / rel_path).write_text(text)\n",
        'write("agent.yaml", """name: a\nmodel: gemma-4-31b-it-qat-w4a16-ct\ninstruction: !include prompts/system.md\n""")\n',
        'write("eval_config.yaml", "evaluation:\\n  max_tool_calls: 28\\n  max_time_minutes: 8\\n")\n'
        'write("prompts/system.md", "Be brief.")\n'
        'write("notes.txt", "not a submission file")\n'
        'print("agent.yaml", "model: gemma-4-e4b-it")\n',
    )
    files = isc.extract_files(nb)
    assert "notes.txt" not in files and "model: gemma-4-31b" in files["agent.yaml"]
    s = isc.extract_settings(nb)
    assert s["model_code"] == "31b" and (s["max_tool_calls_count"], s["max_time_minutes"]) == (28, 8)
    assert s["prompt_sha256"] == hashlib.sha256(b"Be brief.").hexdigest()


@pytest.mark.parametrize("text", [
    "Local 31B ~33/100 vs LB ~7/58 (~12%); top LB 0.29 ~ our local rate.",
    "the leaders sit at LB 0.24 this week",
    "the median public score 0.12 on the board",
    "first-place team scored 0.24",
])
def test_a_score_about_the_board_or_another_team_is_not_a_claim(text):
    assert isc.parse_claimed_score(text) is None


def test_own_claims_next_to_a_board_score_still_count():
    assert isc.parse_claimed_score("The top LB is 0.24; my v7 files scored 0.08.") == pytest.approx(0.08)


TOPS = {"small": 0.12, "main": 0.24}


@pytest.mark.parametrize("model, claim, kept, above", [
    ("e4b", "0.15", "", "false"),     # above the small board's top: not this E4B entry's own public score
    ("e4b", "0.10", "0.10", "true"),
    ("31b", "0.22", "0.22", "true"),
    ("31b", "0.29", "", "false"),     # above the main board's top
    ("unknown", "0.41", "", "false"),  # above both boards' tops
])
def test_a_claim_above_its_boards_top_is_cleared(model, claim, kept, above):
    (row,) = isc.set_flags([_row(model_code=model, claimed_score_ratio=claim, claimed_score_text=f"LB {claim}")],
                           [], OUR_BEST, board_tops=TOPS)
    assert row["claimed_score_ratio"] == kept and row["is_above_our_best"] == above
    assert row["claimed_score_text"] == f"LB {claim}", "the words stay, for the record"


def test_board_tops_come_from_this_scans_readings_then_the_last_recorded():
    now = [{"board_code": "small", "read_at_ts": "2026-11-27T15:23:00Z", "top_score_ratio": "0.14"}]
    recorded = [{"board_code": "main", "read_at_ts": "2026-11-26T23:19:31Z", "top_score_ratio": "0.24"},
                {"board_code": "small", "read_at_ts": "2026-11-26T23:19:31Z", "top_score_ratio": "0.12"}]
    assert isc.board_tops(now, recorded) == {"small": 0.14, "main": 0.24}
    assert isc.board_tops([], []) == {}


@pytest.mark.parametrize("citation", ['"LB 0.24"', "'LB 0.22'", "“LB 0.24”", "*LB 0.22 | 3 tweaks*", "notebook titled 0.22 public"])
def test_claim_skips_cited_config_titles(citation):
    assert isc.find_claim(f"Baseline {citation} | 3 | 9.33") is None
    assert isc.find_claim(f"Baseline {citation} | my v7 files scored 0.08") == ("scored 0.08", 0.08)
