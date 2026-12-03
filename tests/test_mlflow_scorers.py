"""The per-run measures as MLflow code scorers (#17): each measure is a pure function over a run's steps, so it is
tested here on hand-built steps; the scorers only turn a trace into steps."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("mlflow_scorers", ROOT / "analysis" / "mlflow_scorers.py")
ms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ms)


def step(num, tool, args=None, output=None, input_tokens=0):
    return {"num": num, "tool": tool, "args": args or {}, "output": output or {}, "input_tokens": input_tokens}


def ok(stdout="", exit_code=0):
    return {"status": "ok", "stdout": stdout, "exit_code": exit_code}


def err(stdout="", exit_code=1):
    return {"status": "error", "details": {"stdout": stdout, "stderr": "", "exit_code": exit_code}}


def test_read_existing_test_and_ran_tests():
    steps = [step(1, "read_file", {"filepath": "src/app.py"}, {"status": "ok", "content": "x" * 10}),
             step(2, "read_file", {"filepath": "tests/test_app.py"}, {"status": "ok", "content": "y"})]
    assert ms.read_existing_test(steps) is True
    assert ms.ran_tests(steps) is False
    assert ms.read_existing_test(steps[:1]) is False
    written = [step(1, "write_file", {"filepath": "tests/test_new.py", "content": "..."}),
               step(2, "read_file", {"filepath": "tests/test_new.py"}, {"status": "ok", "content": "y"})]
    assert ms.read_existing_test(written) is False, "a test file the agent wrote is not an existing one"
    assert ms.ran_tests([step(1, "run_command", {"command": "python -m pytest tests -q"}, ok("3 passed"))]) is True


def test_compactions_first_edit_repeats_and_read_share():
    steps = [step(1, "read_file", {"filepath": "a.py", "start_line": 1, "end_line": 50}, {"content": "x" * 300},
                  input_tokens=5000),
             step(2, "read_file", {"filepath": "a.py", "start_line": 1, "end_line": 50}, {"content": "x" * 300},
                  input_tokens=9000),
             step(3, "run_command", {"command": "grep -rn foo ."}, ok("y" * 400), input_tokens=6000),
             step(4, "edit_file", {"filepath": "a.py", "old_string": "a", "new_string": "b"},
                  {"status": "ok", "diff": "z" * 0}, input_tokens=7000)]
    assert ms.compaction_count(steps) == 1, "9000 -> 6000 is a drop of more than 1,500 prompt tokens"
    assert ms.first_edit_step(steps) == 4
    assert ms.first_edit_step(steps[:3]) == -1
    assert ms.repeat_read_count(steps) == 1
    share = ms.read_file_share(steps)
    assert 0.5 < share < 0.7


def test_an_edit_to_a_scratch_or_test_file_is_not_the_first_edit():
    steps = [step(1, "write_file", {"filepath": "/tmp/repro.py", "content": "print(1)"}),
             step(2, "write_file", {"filepath": "tests/test_x.py", "content": "def test(): pass"}),
             step(3, "edit_file", {"filepath": "pkg/mod.py", "old_string": "a", "new_string": "b"}, {"status": "ok"})]
    assert ms.first_edit_step(steps) == 3


def test_patch_size():
    patch = ("diff --git a/pkg/a.py b/pkg/a.py\n--- a/pkg/a.py\n+++ b/pkg/a.py\n@@ -1,2 +1,3 @@\n-x = 1\n+x = 2\n+y = 3\n"
             " z = 4\n--- a/pkg/b.py\n+++ b/pkg/b.py\n@@ -5 +5 @@\n-old\n+new\n")
    assert ms.patch_size(patch) == (3, 2, 2)
    assert ms.patch_size("") == (0, 0, 0)


@pytest.mark.parametrize("steps, expected", [
    ([step(1, "run_command", {"command": "python -m pytest tests/test_app.py -q"}, ok("4 passed in 0.2s")),
      step(2, "submit_patch")], ("existing_test", True)),
    ([step(1, "run_command", {"command": "pytest tests/test_app.py::test_one -x"}, err("1 failed, 3 passed")),
      step(2, "submit_patch")], ("existing_test", False)),
    ([step(1, "write_file", {"filepath": "tests/test_issue.py", "content": "..."}),
      step(2, "run_command", {"command": "python -m pytest tests/test_issue.py"}, ok("1 passed")),
      step(3, "submit_patch")], ("own_script", True)),
    ([step(1, "run_command", {"command": "python -c 'import pkg; print(pkg.f(2))'"}, ok("4")),
      step(2, "submit_patch")], ("own_script", True)),
    ([step(1, "write_file", {"filepath": "/tmp/repro.py", "content": "..."}),
      step(2, "run_command", {"command": "cd /workspace && python3 /tmp/repro.py"}, err("Traceback ...")),
      step(3, "submit_patch")], ("own_script", False)),
    ([step(1, "run_command", {"command": "python3 /tmp/h/find.py parse_date"}, ok("pkg/dates.py:12")),
      step(2, "run_command", {"command": "grep -rn parse ."}, ok("...")),
      step(3, "submit_patch")], ("none", None)),
    ([step(1, "run_command", {"command": "python -m pytest tests -q"}, ok("10 passed")),
      step(2, "submit_patch"),
      step(3, "run_command", {"command": "python -c 'print(1)'"}, err("boom"))], ("existing_test", True)),
    ([step(1, "run_command", {"command": "python -m pytest tests -q"}, ok("2 failed, 8 passed", exit_code=0))],
     ("existing_test", False)),
    ([], ("none", None)),
])
def test_self_check_before_submit(steps, expected):
    assert ms.self_check(steps) == expected


def test_steps_from_a_trace_like_object():
    class Span:
        def __init__(self, name, inputs=None, outputs=None, attributes=None, parent_id="root"):
            self.name, self.inputs, self.outputs = name, inputs, outputs
            self.attributes, self.parent_id = attributes or {}, parent_id

    class Data:
        spans = [Span("fastapi_1", parent_id=None),
                 Span("01 system prompt", outputs={"text": "..."}),
                 Span("03 read_file", {"thinking": "t", "arguments": {"filepath": "a.py"}}, {"content": "abc"},
                      {"step_num": 3, "mlflow.chat.tokenUsage": {"input_tokens": 1200, "output_tokens": 30}}),
                 Span("04 model message", {"thinking": "t", "arguments": None}, {"message": "m"}, {"step_num": 4})]

    class Trace:
        data = Data()

    steps = ms.steps_from_trace(Trace())
    assert [s["tool"] for s in steps] == ["read_file", "model message"]
    assert steps[0]["args"] == {"filepath": "a.py"} and steps[0]["input_tokens"] == 1200 and steps[0]["num"] == 3


def test_steps_from_a_unity_catalog_shape_trace():
    """nlp spec 041 (#23 here): a model turn is an LLM span "model turn"; each tool call a TOOL span named by the tool,
    its arguments as inputs, step_num as an attribute. The same steps come out as from the old shape."""
    class Span:
        def __init__(self, name, span_type, inputs=None, outputs=None, attributes=None, parent_id="root"):
            self.name, self.span_type, self.inputs, self.outputs = name, span_type, inputs, outputs
            self.attributes, self.parent_id = attributes or {}, parent_id

    class Data:
        spans = [Span("fastapi_1", "AGENT", parent_id=None),
                 Span("model turn", "LLM", None, {"message": "t"},
                      {"step_num": 3, "mlflow.chat.tokenUsage": {"input_tokens": 1200, "output_tokens": 30}}),
                 Span("read_file", "TOOL", {"filepath": "a.py"}, {"content": "abc"}, {"step_num": 3}),
                 Span("model turn", "LLM", None, {"message": "m"}, {"step_num": 4}),
                 Span("model turn", "LLM", None, {"message": "two calls"},
                      {"step_num": 5, "mlflow.chat.tokenUsage": {"input_tokens": 1300}}),
                 Span("run_skill_script", "TOOL", {"skill_name": "s"}, {"status": "ok"}, {"step_num": 5}),
                 Span("edit_file", "TOOL", {"filepath": "a.py"}, {"status": "error"}, {"step_num": 5})]

    class Trace:
        data = Data()

    steps = ms.steps_from_trace(Trace())
    assert [(s["num"], s["tool"]) for s in steps] == [(3, "read_file"), (4, "model message"),
                                                      (5, "run_skill_script"), (5, "edit_file")]
    assert steps[0]["args"] == {"filepath": "a.py"} and steps[0]["output"] == {"content": "abc"}
    assert steps[0]["input_tokens"] == 1200 and steps[3]["input_tokens"] == 1300
    assert ms.first_edit_step(steps) == -1          # the only edit failed


@pytest.mark.skipif(importlib.util.find_spec("mlflow") is None, reason="MLflow is not installed: the scorers need it")
def test_every_scorer_is_listed_with_a_version():
    names = {s.name for s in ms.SCORERS}
    assert {"solved", "ended_code", "read_existing_test", "ran_tests", "compaction_count", "first_edit_step",
            "repeat_read_count", "read_file_share", "patch_size", "self_check"} <= names
    assert ms.SCORER_VERSION


def test_a_trace_scored_at_this_version_is_skipped():
    from types import SimpleNamespace

    from analysis import score_new_traces as snt
    now = SimpleNamespace(name="solved", metadata={"scorer_version": ms.SCORER_VERSION})
    old = SimpleNamespace(name="solved", metadata={"scorer_version": "2000-01-01.1"})
    other = SimpleNamespace(name="ran_tests", metadata={"scorer_version": ms.SCORER_VERSION})
    assert snt.already_scored([other, now]) is True
    assert snt.already_scored([old, other]) is False and snt.already_scored(None) is False


def test_score_new_traces_names_a_missing_setting(monkeypatch):
    from analysis import score_new_traces as snt
    monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    with pytest.raises(SystemExit) as e:
        snt.main(["--label", "devset-x"])
    assert "DATABRICKS_HOST" in str(e.value)


def test_already_scored_reads_the_dataframes_assessment_dicts():
    """#25: search_traces' DataFrame gives assessments as dicts, the name under assessment_name."""
    from analysis import score_new_traces as snt
    now = {"assessment_name": "solved", "metadata": {"scorer_version": ms.SCORER_VERSION}}
    assert snt.already_scored([now]) is True
    assert snt.already_scored([{"name": "solved", "metadata": {"scorer_version": ms.SCORER_VERSION}}]) is True
    assert snt.already_scored([{"assessment_name": "solved", "metadata": {"scorer_version": "old"}}]) is False


def test_pick_uses_the_assessments_and_tags_columns_not_the_trace_text():
    pd = pytest.importorskip("pandas")            # CI installs pytest and pyyaml only

    from analysis import score_new_traces as snt
    v = ms.SCORER_VERSION
    df = pd.DataFrame({
        "trace_id": ["a", "b", "c"],
        "trace": ['{"info": {}}'] * 3,                       # JSON text, as search_traces returns it
        "assessments": [[{"assessment_name": "solved", "metadata": {"scorer_version": v}}], [], []],
        "tags": [{"is_resolved": "false"}, {"is_resolved": "true"}, {"is_resolved": "false"}]})
    todo, failed = snt.pick(df)
    assert list(todo.trace_id) == ["b", "c"] and list(failed.trace_id) == ["a", "c"]


def test_uc_trace_attributes_given_as_json_text():
    """#29: Unity Catalog traces give span attributes back as JSON text, e.g. mlflow.chat.tokenUsage as a string."""
    import json as _json

    class Span:
        def __init__(self, name, span_type, inputs=None, outputs=None, attributes=None, parent_id="root"):
            self.name, self.span_type, self.inputs, self.outputs = name, span_type, inputs, outputs
            self.attributes, self.parent_id = attributes or {}, parent_id

    class Data:
        spans = [Span("t", "AGENT", parent_id=None),
                 Span("model turn", "LLM", None, {"message": "t"},
                      {"step_num": "3", "mlflow.chat.tokenUsage": _json.dumps({"input_tokens": 1200, "output_tokens": 30})}),
                 Span("read_file", "TOOL", {"filepath": "a.py"}, {"content": "abc"}, {"step_num": "3"})]

    class Trace:
        data = Data()

    steps = ms.steps_from_trace(Trace())
    assert steps == [{"num": 3, "tool": "read_file", "args": {"filepath": "a.py"}, "output": {"content": "abc"},
                      "input_tokens": 1200}]


def test_patch_scorers_read_root_outputs_given_as_json_text():
    """#80: Unity Catalog can give the root span's outputs back as JSON text; patch_* must still see the diff."""
    import json as _json

    patch = (
        "diff --git a/fastapi/security/utils.py b/fastapi/security/utils.py\n"
        "--- a/fastapi/security/utils.py\n"
        "+++ b/fastapi/security/utils.py\n"
        "@@ -40,7 +40,7 @@ def get_authorization_scheme_param("
        "authorization_header_value: Optional[str]) -> Tuple[str, str]:\n"
        "     if not authorization_header_value:\n"
        '         return "", ""\n'
        '     scheme, _, param = authorization_header_value.partition(" ")\n'
        "-    return scheme, param\n"
        "+    return scheme, param.strip()\n"
    )

    class Span:
        def __init__(self, name, outputs=None, parent_id=None):
            self.name, self.outputs, self.parent_id = name, outputs, parent_id

    class Data:
        spans = [Span("fastapi_14786", outputs=_json.dumps({"patch": patch}), parent_id=None)]

    class Trace:
        data = Data()

    assert ms.patch_size(str(ms._root_outputs(Trace()).get("patch") or "")) == (1, 1, 1)
