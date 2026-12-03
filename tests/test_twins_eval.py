"""Pure parts of the twin-checker measurement on recorded runs (#128)."""
import importlib.util
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("twins_eval", ROOT / "analysis" / "twins_eval.py")
te = importlib.util.module_from_spec(spec)
sys.modules["twins_eval"] = te
spec.loader.exec_module(te)

READ = ("pkg/models.py", "Response.read")
AREAD = ("pkg/models.py", "Response.aread")
OTHER = ("pkg/routing.py", "APIRouter.get")


def test_a_failed_run_that_left_a_twin_the_reference_changed_is_a_hit():
    got = te.score_run({READ}, {AREAD}, {READ, AREAD}, is_solved=False)
    assert got["is_fired"] and got["is_missed_twin"]
    assert got["missed_twin_count"] == 1 and got["false_alarm_count"] == 0 and not got["is_false_alarm"]


def test_a_solved_run_where_the_checker_lists_what_the_reference_left_alone_is_a_false_alarm():
    got = te.score_run({READ}, {AREAD, OTHER}, {READ}, is_solved=True)
    assert got["is_fired"] and got["is_false_alarm"] and not got["is_missed_twin"]
    assert got["false_alarm_count"] == 2


def test_a_solved_run_never_counts_as_a_miss_and_a_silent_checker_never_alarms():
    assert not te.score_run({READ}, {AREAD}, {READ, AREAD}, is_solved=True)["is_missed_twin"]
    quiet = te.score_run({READ}, set(), {READ}, is_solved=False)
    assert not quiet["is_fired"] and not quiet["is_false_alarm"] and not quiet["is_missed_twin"]


def test_the_pass_mark_is_eight_hits_and_at_most_a_quarter_false_alarms():
    assert te.passes(hit_count=8, fired_count=20, false_alarm_count=5)
    assert not te.passes(hit_count=7, fired_count=20, false_alarm_count=0)
    assert not te.passes(hit_count=9, fired_count=20, false_alarm_count=6)
    assert te.passes(hit_count=8, fired_count=0, false_alarm_count=0)


def test_edit_functions_replays_successful_edits_on_library_code(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "models.py").write_text(textwrap.dedent('''
        class Response:
            def read(self):
                return b""

            def json(self):
                return {}
    ''').lstrip())
    edits = [
        {"filepath": "/workspace/pkg/models.py", "old_string": 'return b""', "new_string": 'return b"x"', "ok": True},
        {"filepath": "pkg/models.py", "old_string": "not in the file", "new_string": "x", "ok": True},
        {"filepath": "pkg/models.py", "old_string": "return {}", "new_string": "return []", "ok": False},
        {"filepath": "tests/test_models.py", "old_string": "a", "new_string": "b", "ok": True},
    ]
    assert te.edit_functions(tmp_path, edits) == {("pkg/models.py", "Response.read")}
