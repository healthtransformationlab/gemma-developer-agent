"""The requirement-grounding judge (#20): what it is shown is chosen by a pure function, tested here with no model
call; the judge itself is checked by a pilot and a spot-check, not by unit tests."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
_spec = importlib.util.spec_from_file_location("mlflow_judge", ROOT / "analysis" / "mlflow_judge.py")
mj = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mj)

PATCH = "--- a/pkg/dates.py\n+++ b/pkg/dates.py\n@@ -1,2 +1,2 @@\n-OLD\n+NEW\n"


def step(num, tool, args=None, output=None):
    return {"num": num, "tool": tool, "args": args or {}, "output": output or {}, "input_tokens": 0}


def test_evidence_holds_the_issue_the_patch_and_the_code_read_for_patched_files():
    steps = [step(1, "read_file", {"filepath": "pkg/other.py"}, {"content": "unrelated"}),
             step(2, "read_file", {"filepath": "pkg/dates.py", "start_line": 1, "end_line": 40}, {"content": "def parse(): ..."}),
             step(3, "read_file", {"filepath": "tests/test_dates.py"}, {"content": "def test_parse(): ..."})]
    ev = mj.grounding_evidence(steps, "Dates with dots should parse.", PATCH)
    assert ev["inputs"]["task_text"] == "Dates with dots should parse."
    assert "def parse(): ..." in ev["inputs"]["code_read"]
    assert "unrelated" not in ev["inputs"]["code_read"], "only files the patch touches, while they were read"
    assert "def test_parse(): ..." in ev["inputs"]["code_read"], "tests the agent read are evidence it had"
    assert ev["outputs"]["patch"] == PATCH


def test_falls_back_to_other_reads_when_the_patched_file_was_never_read():
    steps = [step(1, "read_file", {"filepath": "pkg/other.py"}, {"content": "something it read"})]
    ev = mj.grounding_evidence(steps, "t", PATCH)
    assert "something it read" in ev["inputs"]["code_read"]


def test_evidence_is_capped():
    steps = [step(i, "read_file", {"filepath": "pkg/dates.py", "start_line": i}, {"content": "x" * 5000}) for i in range(10)]
    ev = mj.grounding_evidence(steps, "t", PATCH, max_chars=12000)
    assert len(ev["inputs"]["code_read"]) <= 12500


def test_a_run_with_no_patch_is_not_judged():
    assert mj.grounding_evidence([], "t", "") is None


def test_the_judge_names_its_values_model_and_version():
    assert mj.JUDGE_MODEL == "databricks:/databricks-gpt-oss-120b"
    assert mj.VALUES == ("supported", "partial", "contradicted", "insufficient", "unknown")
    assert mj.JUDGE_VERSION
    text = mj.INSTRUCTIONS
    assert "{{ inputs }}" in text and "{{ outputs }}" in text and "{{ trace }}" not in text
    assert "quote" in text.lower() and "unknown" in text
