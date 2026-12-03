"""Pure parts of the big-fix routing pre-check (#146): the cue, the partial-fix classifier, the size and the budget."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("big_fix_precheck", ROOT / "analysis" / "big_fix_precheck.py")
bf = importlib.util.module_from_spec(spec)
sys.modules["big_fix_precheck"] = bf
spec.loader.exec_module(bf)

PATCH = """diff --git a/pkg/core.py b/pkg/core.py
--- a/pkg/core.py
+++ b/pkg/core.py
@@ -1,2 +1,4 @@
 x = 1
+y = 2
+z = 3
-w = 0
diff --git a/tests/test_core.py b/tests/test_core.py
--- a/tests/test_core.py
+++ b/tests/test_core.py
@@ -1 +1,2 @@
+assert y == 2
diff --git a/docs/en/release-notes.md b/docs/en/release-notes.md
--- a/docs/en/release-notes.md
+++ b/docs/en/release-notes.md
@@ -1 +1,2 @@
+* note
diff --git a/pkg/new_mod.py b/pkg/new_mod.py
--- /dev/null
+++ b/pkg/new_mod.py
@@ -0,0 +1 @@
+def f(): pass
diff --git a/pkg/gone.py b/pkg/gone.py
--- a/pkg/gone.py
+++ /dev/null
@@ -1 +0,0 @@
-old = 1
"""


def test_added_lines_leave_out_tests_and_docs():
    # 2 in pkg/core.py and 1 in pkg/new_mod.py; the test file and the release notes do not count
    assert bf.fix_added_line_count(PATCH) == 3


def test_reference_files_are_non_test_python_files_including_created_and_deleted_ones():
    assert bf.reference_files(PATCH) == {"pkg/core.py", "pkg/new_mod.py", "pkg/gone.py"}


def test_patch_files_strip_prefixes():
    agent = "--- a/workspace/pkg/core.py\n+++ b/workspace/pkg/core.py\n@@ -1 +1 @@\n-a\n+b\n"
    assert bf.patch_files(agent) == {"pkg/core.py"}


def test_coverage_code_classifies_partial_full_other_and_missing_patches():
    ref = {"pkg/a.py", "pkg/b.py"}
    one = "--- a/pkg/a.py\n+++ b/pkg/a.py\n@@ -1 +1 @@\n-x\n+y\n"
    both = one + "--- a/pkg/b.py\n+++ b/pkg/b.py\n@@ -1 +1 @@\n-x\n+y\n"
    other = "--- a/pkg/c.py\n+++ b/pkg/c.py\n@@ -1 +1 @@\n-x\n+y\n"
    assert bf.coverage_code(one, ref) == "some_reference_files"
    assert bf.coverage_code(both, ref) == "all_reference_files"
    assert bf.coverage_code(both + other, ref) == "all_reference_files"
    assert bf.coverage_code(other, ref) == "other_files_only"
    assert bf.coverage_code("", ref) == "no_patch"
    assert bf.coverage_code("   \n", ref) == "no_patch"
    assert bf.coverage_code(None, ref) == "not_recorded"


def test_a_test_file_in_the_agent_patch_does_not_count_toward_the_reference():
    ref = {"pkg/a.py", "pkg/b.py"}
    one_and_test = ("--- a/pkg/a.py\n+++ b/pkg/a.py\n@@ -1 +1 @@\n-x\n+y\n"
                    "--- a/tests/test_b.py\n+++ b/tests/test_b.py\n@@ -1 +1 @@\n-x\n+y\n")
    assert bf.coverage_code(one_and_test, ref) == "some_reference_files"


SMALL = """`Console.print` drops the last line when `soft_wrap=True`.

```python
from rich.console import Console
from rich.table import Table, Column
Console().print("a\\nb", soft_wrap=True, end="", markup=False, highlight=False)
```

Expected both lines.
"""

BIG = """Add a new `max_width` option to `Table` and `Panel`, and expose it in `Console.print`.

- Add `Table.max_width` and pass it through `Table.__rich_console__`
- Add `Panel.max_width`
- Update `rich/table.py`, `rich/panel.py` and `docs/source/tables.rst`

We also need the `measure` helper to respect it. It should also work with `Columns`.
"""


def test_the_cue_ignores_identifiers_inside_fenced_code():
    cues = bf.big_fix_cues(SMALL)
    assert cues["identifier_count"] == 2  # Console.print, soft_wrap; the code block's names are left out
    assert cues["list_item_count"] == 0
    assert cues["file_path_count"] == 0
    assert not cues["is_new_name_asked"]
    assert cues["also_count"] == 0
    assert cues["cue_count"] == 0 and not cues["is_cue_fired"]


def test_the_cue_fires_on_an_issue_that_names_several_places_and_asks_for_a_new_option():
    cues = bf.big_fix_cues(BIG)
    assert cues["identifier_count"] >= 5
    assert cues["list_item_count"] == 3
    assert cues["file_path_count"] == 3
    assert cues["is_new_name_asked"]
    assert cues["also_count"] == 2
    assert cues["cue_count"] == 5 and cues["is_cue_fired"]


def test_checkboxes_urls_and_comments_are_not_counted():
    text = ("<!-- - template item\n- another -->\n- [x] tests added\n- [ ] docs\n* [X] done\n"
            "See https://github.com/org/repo/pull/1 and www.example.com/a/b for details.\n")
    cues = bf.big_fix_cues(text)
    assert cues["list_item_count"] == 0
    assert cues["file_path_count"] == 0


def test_numbered_items_and_add_support_count():
    text = "1. first thing\n2) second thing\n3. third\n\nThis PR adds support for HTTP/2.\n"
    cues = bf.big_fix_cues(text)
    assert cues["list_item_count"] == 3
    assert cues["is_new_name_asked"]


def test_the_new_name_cue_needs_the_noun_within_four_words_of_the_verb():
    assert bf.big_fix_cues("Introduce a new `retry` keyword argument.")["is_new_name_asked"]
    assert bf.big_fix_cues("Added properties for the width.")["is_new_name_asked"]
    assert not bf.big_fix_cues("Add a check so that the rendering of the long table method works.")[
        "is_new_name_asked"]


def test_two_cues_are_needed_to_fire():
    one = bf.big_fix_cues("Please add a new parameter.")
    assert one["cue_count"] == 1 and not one["is_cue_fired"]
    two = bf.big_fix_cues("Please add a new parameter. It should also be documented, and also tested.")
    assert two["cue_count"] == 2 and two["is_cue_fired"]


def _span(name, st):
    return {"name": name, "st": str(st)}


def test_budget_is_read_at_the_last_submit_and_leaves_out_the_install():
    s = 1_000_000_000
    spans = [_span("run_skill_script", 1 * s), _span("run_command", 2 * s), _span("edit_file", 3 * s),
             _span("submit_patch", 4 * s), _span("read_file", 5 * s), _span("submit_patch", 100 * s)]
    got = bf.budget_left(spans, 0, 200 * s, max_calls=36, max_seconds=480)
    # counted calls: run_command, edit_file, submit_patch, read_file, submit_patch -> the last submit is call 5
    assert got == {"calls_left_count": 31, "seconds_left": 380.0, "is_submitted": True}


def test_a_run_without_submit_is_read_at_its_end():
    s = 1_000_000_000
    spans = [_span("run_skill_script", 1 * s)] + [_span("read_file", (i + 2) * s) for i in range(36)]
    got = bf.budget_left(spans, 0, 470 * s, max_calls=36, max_seconds=480)
    assert got == {"calls_left_count": 0, "seconds_left": 10.0, "is_submitted": False}


def test_room_needs_both_four_calls_and_sixty_seconds():
    assert bf.has_room(4, 60)
    assert not bf.has_room(3, 300)
    assert not bf.has_room(20, 59.9)


def test_switch_scores_and_marks():
    rows = ([{"is_big_fix": True, "is_cue_fired": True}] * 7 + [{"is_big_fix": True, "is_cue_fired": False}] * 3
            + [{"is_big_fix": False, "is_cue_fired": True}] * 2 + [{"is_big_fix": False, "is_cue_fired": False}] * 8)
    got = bf.switch_scores(rows)
    assert got["recall"] == 0.7 and got["small_share"] == 0.2 and got["precision"] == 7 / 9
    assert bf.switch_passes(got)
    assert not bf.switch_passes({**got, "recall": 0.69})
    assert not bf.switch_passes({**got, "small_share": 0.21})
    assert bf.share_passes(5, 10) and not bf.share_passes(4, 10) and not bf.share_passes(0, 0)
