"""Pure parts of the find.py --show estimate (#124)."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("find_show_eval", ROOT / "analysis" / "find_show_eval.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def test_find_names_takes_the_names_and_quoted_messages():
    cmd = 'python3 /tmp/h/find.py analyze_param "Cannot specify Depends for type Response"'
    assert ev.find_names(cmd) == ["analyze_param", "Cannot specify Depends for type Response"]


def test_find_names_ignores_tests_calls_and_other_commands():
    assert ev.find_names("python3 /tmp/h/find.py --tests fastapi/routing.py get") is None
    assert ev.find_names("grep -rn foo .") is None
    assert ev.find_names("cd /workspace && python3 /tmp/h/find.py Table add_row | head -50") == ["Table", "add_row"]


def test_shown_ranges_reads_the_code_headers_and_the_40_line_window():
    out = ("Functions to read first:\n  a.py:3  def f\nCode of the functions to read first:\n"
           "== pkg/a.py:3-10\n   3: def f():\n== pkg/b.py:20-200\n  20: def g():\n... (cut)")
    assert ev.shown_ranges(out) == [("pkg/a.py", 3, 10), ("pkg/b.py", 20, 59)]


def test_a_read_is_covered_when_most_of_it_is_inside_the_shown_code():
    ranges = [("pkg/a.py", 10, 49)]
    assert ev.is_covered(("pkg/a.py", 12, 40), ranges)
    assert ev.is_covered(("/workspace/pkg/a.py", 10, 55), ranges)  # 40 of 46 lines inside
    assert not ev.is_covered(("pkg/a.py", 40, 120), ranges)
    assert not ev.is_covered(("pkg/b.py", 12, 40), ranges)


def test_a_read_without_a_range_is_never_covered():
    assert not ev.is_covered(("pkg/a.py", None, None), [("pkg/a.py", 1, 40)])
