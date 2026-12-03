"""The per-run measures as MLflow code scorers (#17).

Each measure is a pure function over a run's steps, so it is tested on hand-built steps (tests/test_mlflow_scorers.py);
the scorers only turn an MLflow trace into steps and call them. No model is called: every scorer is deterministic and
free. Traces are the ones the loader writes to the experiment /Shared/gemma-agent-runs: one root span per task-run,
one child span per agent step named "NN tool" (or "NN model message"), the step's arguments under
inputs["arguments"], the tool's output as outputs, token use in the attribute mlflow.chat.tokenUsage, and the run's
facts as trace tags (is_resolved, ended_code). The root span's outputs hold the patch handed in.

    import mlflow
    from analysis.mlflow_scorers import SCORERS
    mlflow.genai.evaluate(data=traces, scorers=SCORERS)
"""
from __future__ import annotations

import json
import re

SCORER_VERSION = "2026-11-21.1"   # .1 (#80): root outputs given as JSON text

TEST_PATH = re.compile(r"(?i)(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")
SCRATCH_PATH = re.compile(r"(?i)^/tmp/|(^|/)(repro|reproduce|scratch|check|debug|demo|try)[^/]*\.py$")
HELPER = re.compile(r"/tmp/h/(find|edit)\.py|\bpip3? install\b")
PYTEST = re.compile(r"\bpytest\b|\bpython3?\s+-m\s+unittest\b")
FAILED = re.compile(r"\b\d+ (failed|errors?)\b|Traceback \(most recent call last\)|Traceback|AssertionError|^E\s",
                    re.M)
EDIT_TOOLS = {"edit_file", "write_file"}
SKIP_SPANS = {"system prompt", "issue"}
COMPACTION_DROP = 1500   # a drop of more than this many prompt tokens between steps counts as a compaction


# ---- steps -------------------------------------------------------------------------------------------------------

def _span_type(span) -> str:
    kind = getattr(span, "span_type", None) or (span.attributes or {}).get("mlflow.spanType") or ""
    return str(kind).strip('"')


def _attr(value):
    """A span attribute as MLflow gives it back: Unity Catalog traces return them as JSON text (#29)."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def _steps_uc_shape(spans: list) -> list[dict]:
    """nlp spec 041's shape: one step per TOOL span (named by the tool, arguments as inputs), and one "model message"
    step per model turn that called no tool; a step's input tokens are its turn's."""
    turns = {}
    for span in spans:
        if span.name == "model turn":
            attrs = span.attributes or {}
            usage = _attr(attrs.get("mlflow.chat.tokenUsage")) or {}
            usage = usage if isinstance(usage, dict) else {}
            turns[int(_attr(attrs.get("step_num")) or 0)] = (span, int(usage.get("input_tokens") or 0))
    steps, called = [], set()
    for span in spans:
        if _span_type(span) != "TOOL":
            continue
        num = int(_attr((span.attributes or {}).get("step_num")) or 0)
        called.add(num)
        inputs, outputs = _attr(span.inputs), _attr(span.outputs)
        steps.append({"num": num, "tool": span.name, "args": inputs if isinstance(inputs, dict) else {},
                      "output": outputs, "input_tokens": turns.get(num, (None, 0))[1]})
    for num, (span, tokens) in turns.items():
        if num not in called:
            steps.append({"num": num, "tool": "model message", "args": {}, "output": span.outputs,
                          "input_tokens": tokens})
    return sorted(steps, key=lambda s: s["num"])                 # stable: calls of one turn keep their order


def steps_from_trace(trace) -> list[dict]:
    """The agent's steps, in order, as dicts with num, tool, args, output and input_tokens. Reads both trace shapes:
    the hand-loaded one (a span "NN tool" per step) and nlp spec 041's (a "model turn" span and a TOOL span per call)."""
    children = [s for s in trace.data.spans if getattr(s, "parent_id", None) is not None]
    if any(s.name == "model turn" for s in children):
        return _steps_uc_shape(children)
    steps = []
    for span in trace.data.spans:
        if getattr(span, "parent_id", None) is None:
            continue                                       # the root span is the task-run, not a step
        prefix, _, rest = (span.name or "").partition(" ")
        if rest in SKIP_SPANS:
            continue
        attrs = span.attributes or {}
        inputs = span.inputs if isinstance(span.inputs, dict) else {}
        args = inputs.get("arguments")
        if isinstance(args, list):
            args = args[0] if args else {}
        usage = attrs.get("mlflow.chat.tokenUsage") or {}
        num = attrs.get("step_num")
        if num is None:
            num = int(prefix) if prefix.isdigit() else len(steps) + 1
        steps.append({"num": int(num), "tool": rest.split(", ")[0], "args": args if isinstance(args, dict) else {},
                      "output": span.outputs, "input_tokens": int(usage.get("input_tokens") or 0)})
    return sorted(steps, key=lambda s: s["num"])


def _norm(path: str) -> str:
    path = str(path or "").strip().strip("'\"")
    for root in ("/workspace/", "/work/", "./"):
        if path.startswith(root):
            path = path[len(root):]
    return path


def _path(args: dict) -> str:
    return _norm(args.get("filepath") or args.get("file_path") or args.get("path") or "")


def _text(output) -> str:
    return output if isinstance(output, str) else json.dumps(output or "", default=str)


def _written_before(steps: list[dict], index: int) -> set[str]:
    return {_path(s["args"]) for s in steps[:index] if s["tool"] == "write_file"}


# ---- measures ----------------------------------------------------------------------------------------------------

def read_existing_test(steps: list[dict]) -> bool:
    """The agent opened a test file of the repository, one it had not written itself in this run."""
    for i, s in enumerate(steps):
        if s["tool"] == "read_file" and TEST_PATH.search(_path(s["args"])) and \
                _path(s["args"]) not in _written_before(steps, i):
            return True
    return False


def ran_tests(steps: list[dict]) -> bool:
    return any(s["tool"] == "run_command" and PYTEST.search(str(s["args"].get("command") or "")) for s in steps)


def compaction_count(steps: list[dict]) -> int:
    """How many times the prompt shrank by more than COMPACTION_DROP tokens from one model call to the next."""
    count, previous = 0, 0
    for s in steps:
        tokens = s["input_tokens"]
        if tokens and previous and previous - tokens > COMPACTION_DROP:
            count += 1
        previous = tokens or previous
    return count


def _is_source_edit(s: dict) -> bool:
    if s["tool"] in EDIT_TOOLS:
        path = _path(s["args"])
        failed = isinstance(s["output"], dict) and s["output"].get("status") == "error"
        return bool(path) and not TEST_PATH.search(path) and not SCRATCH_PATH.search(path) and not failed
    return s["tool"] == "run_command" and "/tmp/h/edit.py" in str(s["args"].get("command") or "")


def first_edit_step(steps: list[dict]) -> int:
    """The step number of the first successful edit to a source file (not a test or scratch file); -1 if none."""
    return next((s["num"] for s in steps if _is_source_edit(s)), -1)


def repeat_read_count(steps: list[dict]) -> int:
    """Reads of a file range the agent had already read."""
    seen, repeats = set(), 0
    for s in steps:
        if s["tool"] == "read_file":
            key = (_path(s["args"]), s["args"].get("start_line"), s["args"].get("end_line"))
            repeats += key in seen
            seen.add(key)
    return repeats


def read_file_share(steps: list[dict]) -> float:
    """The share of all tool-output characters that came from read_file."""
    total = read = 0
    for s in steps:
        if s["tool"] in ("", "model message") or s["output"] is None:
            continue
        n = len(_text(s["output"]))
        total += n
        read += n if s["tool"] == "read_file" else 0
    return round(read / total, 3) if total else 0.0


def patch_size(patch: str) -> tuple[int, int, int]:
    """(lines added, lines removed, files changed) in a unified diff."""
    added = removed = files = 0
    for line in (patch or "").splitlines():
        if line.startswith("+++ "):
            files += 1
        elif line.startswith("+"):
            added += 1
        elif line.startswith("-") and not line.startswith("--- "):
            removed += 1
    return added, removed, files


def _check_kind(command: str, written: set[str]) -> str | None:
    """existing_test, own_script, or None when the command is not a check."""
    if not command or HELPER.search(command):
        return None
    files = [_norm(p) for p in re.findall(r"([\w./-]+\.py)\b", command)]
    if PYTEST.search(command):
        if files and all(f in written for f in files):
            return "own_script"
        return "existing_test"
    if re.search(r"\bpython3?\s+(-\w+\s+)*-c\b|\bpython3?\b[^|;&]*<<", command):
        return "own_script"
    if re.search(r"\bpython3?\b", command) and files:
        return "own_script"
    return None


def _passed(output) -> bool:
    if not isinstance(output, dict):
        return not FAILED.search(_text(output))
    details = output.get("details") if isinstance(output.get("details"), dict) else {}
    code = output.get("exit_code", details.get("exit_code"))
    text = " ".join(str(x) for x in (output.get("stdout"), output.get("stderr"), output.get("error_message"),
                                     details.get("stdout"), details.get("stderr")) if x)
    if output.get("status") == "error" or code not in (None, 0):
        return False
    return not FAILED.search(text)


def self_check(steps: list[dict]) -> tuple[str, bool | None]:
    """What the agent last ran as a check before it submitted (before its last submit_patch, or before the end if it
    never submitted): ("existing_test" | "own_script", passed), or ("none", None)."""
    end = max((i for i, s in enumerate(steps) if s["tool"] == "submit_patch"), default=len(steps))
    for i in range(end - 1, -1, -1):
        s = steps[i]
        if s["tool"] != "run_command":
            continue
        kind = _check_kind(str(s["args"].get("command") or ""), _written_before(steps, i))
        if kind:
            return kind, _passed(s["output"])
    return "none", None


# ---- scorers -----------------------------------------------------------------------------------------------------

def _tags(trace) -> dict:
    return dict(getattr(trace.info, "tags", None) or {})


def _root_outputs(trace) -> dict:
    """The root span's outputs as a dict. Unity Catalog traces can return them as JSON text (#80)."""
    root = next((s for s in trace.data.spans if getattr(s, "parent_id", None) is None), None)
    if root is None:
        return {}
    outputs = _attr(root.outputs)
    return outputs if isinstance(outputs, dict) else {}


def _build_scorers():
    from mlflow.entities import Feedback
    from mlflow.genai.scorers import scorer

    meta = {"scorer_version": SCORER_VERSION}

    def fb(name, value, rationale=""):
        return Feedback(name=name, value=value, rationale=rationale or None, metadata=meta)

    @scorer(name="solved")
    def solved(trace):
        return fb("solved", _tags(trace).get("is_resolved") == "true", "the task's hidden tests passed")

    @scorer(name="ended_code")
    def ended_code(trace):
        return fb("ended_code", _tags(trace).get("ended_code") or "unknown",
                  "how the run ended: ended itself, time cap, call cap or error")

    @scorer(name="read_existing_test")
    def read_existing_test_s(trace):
        return fb("read_existing_test", read_existing_test(steps_from_trace(trace)))

    @scorer(name="ran_tests")
    def ran_tests_s(trace):
        return fb("ran_tests", ran_tests(steps_from_trace(trace)))

    @scorer(name="compaction_count")
    def compaction_count_s(trace):
        return fb("compaction_count", compaction_count(steps_from_trace(trace)))

    @scorer(name="first_edit_step")
    def first_edit_step_s(trace):
        return fb("first_edit_step", first_edit_step(steps_from_trace(trace)), "-1 means no source edit")

    @scorer(name="repeat_read_count")
    def repeat_read_count_s(trace):
        return fb("repeat_read_count", repeat_read_count(steps_from_trace(trace)))

    @scorer(name="read_file_share")
    def read_file_share_s(trace):
        return fb("read_file_share", read_file_share(steps_from_trace(trace)))

    @scorer(name="patch_size")
    def patch_size_s(trace):
        added, removed, files = patch_size(str(_root_outputs(trace).get("patch") or ""))
        return [fb("patch_added_line_count", added), fb("patch_removed_line_count", removed),
                fb("patch_file_count", files)]

    @scorer(name="self_check")
    def self_check_s(trace):
        kind, passed = self_check(steps_from_trace(trace))
        out = [fb("self_check_kind", kind, "what the agent last ran as a check before submitting")]
        if passed is not None:
            out.append(fb("self_check_passed", passed))
        return out

    return [solved, ended_code, read_existing_test_s, ran_tests_s, compaction_count_s, first_edit_step_s,
            repeat_read_count_s, read_file_share_s, patch_size_s, self_check_s]


try:
    SCORERS = _build_scorers()
except ImportError:            # MLflow not installed: the pure measures above still work
    SCORERS = []
