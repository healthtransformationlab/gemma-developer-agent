"""A requirement-grounding judge for failed agent runs (#20).

Question: is the change the agent's patch makes the one the task text asks for? It separates "misread the task" from
"read it right and coded it wrong", which the code scorers (#17) cannot. The judge sees only what the agent could
see: the task text, the code the agent read for the files its patch touches, and the patch. It never sees the
reference fix or the hidden tests. Evidence selection is a pure function (tested in tests/test_mlflow_judge.py); the
judge is MLflow's make_judge on a Databricks serving endpoint that the workspace's Free Edition provides.

    import mlflow
    from analysis.mlflow_judge import GROUNDING_SCORER
    mlflow.genai.evaluate(data=failed_traces, scorers=[GROUNDING_SCORER])
"""
from __future__ import annotations

import json
import re

JUDGE_MODEL = "databricks:/databricks-gpt-oss-120b"
JUDGE_VERSION = "2026-11-17.1"
VALUES = ("supported", "partial", "contradicted", "insufficient", "unknown")

INSTRUCTIONS = """You review a change that an automated coding agent made to a Python repository.

{{ inputs }} holds the task text the agent was given and the code it read before changing anything.
{{ outputs }} holds the agent's patch, a unified diff.

Judge one thing: is the change in behaviour that the patch makes the change the task text asks for? Judge only from
the task text and the code shown. Do not reward style, and do not guess at tests you cannot see.

Answer exactly one of:
- supported: the patch makes the change the task text asks for, in the place the code shows it belongs, and does
  nothing the text rules out.
- partial: the patch addresses the right behaviour but misses part of what the text asks (a case, a parameter, a
  name, a second place), or only works around the problem.
- contradicted: the patch changes behaviour the text did not ask to change, or does something the text rules out,
  or fixes a different problem.
- insufficient: the task text and the code shown do not say enough to tell what change is required.
- unknown: you cannot tell for another reason.

In your rationale, quote the line of the task text or of the code that your answer rests on. If you are unsure,
answer insufficient or unknown rather than guess."""

TEST_PATH = re.compile(r"(?i)(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")


def _norm(path: str) -> str:
    path = str(path or "").strip()
    for root in ("/workspace/", "/work/", "./", "a/", "b/"):
        if path.startswith(root):
            path = path[len(root):]
    return path


def _content(output) -> str:
    if isinstance(output, dict):
        return str(output.get("content") or output.get("stdout") or "")
    return str(output or "")


def grounding_evidence(steps: list[dict], issue: str, patch: str, max_chars: int = 12000) -> dict | None:
    """What the judge is shown: {"inputs": {"task_text", "code_read"}, "outputs": {"patch"}}; None when there is no
    patch to judge. code_read is what the agent read of the files its patch touches, plus any test file it read; if
    it read none of those, its other reads. Capped at max_chars."""
    if not str(patch or "").strip():
        return None
    patched = {_norm(p) for p in re.findall(r"^\+\+\+ (\S+)", patch, re.M)}
    reads = [s for s in steps if s.get("tool") == "read_file"]
    chosen = [s for s in reads if _norm(s["args"].get("filepath") or "") in patched
              or TEST_PATH.search(_norm(s["args"].get("filepath") or ""))]
    if not any(_norm(s["args"].get("filepath") or "") in patched for s in chosen):
        chosen = reads
    parts, used = [], 0
    for s in chosen:
        a = s["args"]
        head = f"### {a.get('filepath')} lines {a.get('start_line', '?')}-{a.get('end_line', '?')}\n"
        body = _content(s["output"])
        room = max_chars - used - len(head)
        if room <= 200:
            break
        parts.append(head + body[:room])
        used += len(head) + min(len(body), room)
    return {"inputs": {"task_text": str(issue or ""), "code_read": "\n\n".join(parts) or "(the agent read no file)"},
            "outputs": {"patch": str(patch)}}


def build_judge():
    from typing import Literal

    from mlflow.genai.judges import make_judge
    return make_judge(name="requirement_grounding", instructions=INSTRUCTIONS, model=JUDGE_MODEL,
                      feedback_value_type=Literal["supported", "partial", "contradicted", "insufficient", "unknown"],
                      generate_rationale_first=True)


def _build_scorer():
    from mlflow.genai.scorers import scorer
    from mlflow_scorers import steps_from_trace

    judge = build_judge()

    @scorer(name="requirement_grounding")
    def requirement_grounding(trace):
        root = next((s for s in trace.data.spans if getattr(s, "parent_id", None) is None), None)
        issue = (root.inputs or {}).get("issue", "") if root is not None and isinstance(root.inputs, dict) else ""
        patch = (root.outputs or {}).get("patch", "") if root is not None and isinstance(root.outputs, dict) else ""
        evidence = grounding_evidence(steps_from_trace(trace), issue, patch)
        if evidence is None:
            return None                       # no patch handed in: nothing to judge
        feedback = judge(inputs=evidence["inputs"], outputs=evidence["outputs"])
        feedback.metadata = {**(feedback.metadata or {}), "judge_version": JUDGE_VERSION, "judge_model": JUDGE_MODEL,
                             "evidence_chars": str(len(json.dumps(evidence)))}
        return feedback

    return requirement_grounding


try:
    GROUNDING_SCORER = _build_scorer()
except ImportError:            # MLflow not installed: grounding_evidence still works
    GROUNDING_SCORER = None
