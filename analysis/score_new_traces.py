"""Score the traces one load just wrote (#23): the code scorers, at the pinned SCORER_VERSION, on one run label.

Traces arrive in batches (healthtransformationlab/health-transformation-lab-nlp kaggle/load_agent_traces.py), so a
scheduled monitor would spend compute on an empty queue. Run this right after a load instead. A trace that already has
the scorers' values at this version is skipped, so running it twice scores once. The grounding judge (#20) runs only
with --judge, and only on runs that failed.

    python analysis/score_new_traces.py --label devset-m31be-c1
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mlflow_scorers import SCORER_VERSION   # noqa: E402

DEFAULT_EXPERIMENT = "/Shared/coding-agent-runs"   # nlp databricks/resources/agent_traces.yml
LABEL = re.compile(r"^[\w.-]+$")


def already_scored(assessments, version: str = SCORER_VERSION) -> bool:
    """True when the trace has the "solved" scorer's value at this version (every code scorer writes one per run)."""
    for a in assessments if assessments is not None else []:
        name = getattr(a, "name", None) if not isinstance(a, dict) else (a.get("assessment_name") or a.get("name"))
        meta = (getattr(a, "metadata", None) if not isinstance(a, dict) else a.get("metadata")) or {}
        if name == "solved" and meta.get("scorer_version") == version:
            return True
    return False


def pick(df):
    """(todo, failed): the traces not yet scored at SCORER_VERSION, and the runs that failed. Reads search_traces'
    assessments and tags columns; its trace column is JSON text (#25)."""
    todo = df[[not already_scored(a) for a in df["assessments"]]]
    failed = df[[(t or {}).get("is_resolved") == "false" for t in df["tags"]]]
    return todo, failed


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--label", required=True)
    p.add_argument("--experiment", default=os.environ.get("AGENT_TRACE_EXPERIMENT") or DEFAULT_EXPERIMENT)
    p.add_argument("--judge", action="store_true", help="also run the grounding judge on failed runs (a model call each)")
    a = p.parse_args(argv)
    if not LABEL.match(a.label):
        sys.exit(f"--label {a.label!r}: letters, digits, '.', '_' and '-' only")
    if not os.environ.get("DATABRICKS_HOST"):
        sys.exit("DATABRICKS_HOST is not set: the workspace whose traces to score")

    import mlflow
    from mlflow_scorers import SCORERS
    mlflow.set_tracking_uri("databricks")
    exp = mlflow.get_experiment_by_name(a.experiment)
    if exp is None:
        sys.exit(f"{a.experiment} does not exist")
    # evaluate() logs its run and the assessments to the active experiment; set it with its own Unity Catalog
    # location, as the loader does, so nothing is written to MLflow's default storage (#25).
    mlflow.set_experiment(experiment_id=exp.experiment_id, trace_location=getattr(exp, "trace_location", None))
    df = mlflow.search_traces(locations=[exp.experiment_id], filter_string=f"tags.run_label = '{a.label}'")
    if df.empty:
        print(f"{a.label}: no traces in {a.experiment}")
        return 0
    todo, failed = pick(df)
    print(f"{a.label}: {len(df)} traces, {len(todo)} not yet scored at {SCORER_VERSION}")
    if len(todo):
        mlflow.genai.evaluate(data=todo, scorers=SCORERS)
    if a.judge:
        from mlflow_judge import GROUNDING_SCORER
        if len(failed):
            mlflow.genai.evaluate(data=failed, scorers=[GROUNDING_SCORER])
    return 0


if __name__ == "__main__":
    sys.exit(main())
