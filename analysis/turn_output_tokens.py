"""Where a 31B task's time goes: output tokens per model turn, split into visible message text, code copied into
messages, and the rest (thinking and tool-call arguments) (#132). CPU estimate from recorded runs.

usage: python analysis/turn_output_tokens.py <turns.jsonl> <out.csv>
turns.jsonl: one JSON object per model turn (run_label, solved, trace_id, secs, out_tok, in_tok, msg), exported from
health_transformation_lab.ops_agent_trace.coding_agent_otel_spans where name = 'model turn' (out_tok and in_tok from
attributes gen_ai.usage.output_tokens / input_tokens, msg from mlflow.spanOutputs.message).
"""
import csv
import json
import re
import sys
from collections import defaultdict

CHARS_PER_TOKEN = 3.6
CODE = re.compile(r"```.*?```", re.S)


def split_turn(out_tok, msg):
    """(visible message tokens, copied-code tokens), each capped at the turn's output tokens."""
    code_chars = sum(len(m) for m in CODE.findall(msg or ""))
    return min(out_tok, len(msg or "") / CHARS_PER_TOKEN), min(out_tok, code_chars / CHARS_PER_TOKEN)


def main(turns_path, out_path):
    agg = defaultdict(lambda: defaultdict(float))
    for line in open(turns_path):
        r = json.loads(line)
        hw = "kaggle_4xl4" if r["run_label"].startswith("k-") else "colab_a100"
        out = float(r.get("out_tok") or 0)
        msg_tok, code_tok = split_turn(out, r.get("msg"))
        a = agg[hw]
        a["turn_count"] += 1
        a["output_tokens"] += out
        a["message_tokens"] += msg_tok
        a["copied_code_tokens"] += code_tok
        a["seconds"] += float(r.get("secs") or 0)
        agg[hw + "_traces"][r["trace_id"]] = 1
    rows = []
    for hw in ("kaggle_4xl4", "colab_a100"):
        a = agg[hw]
        n = a["turn_count"] or 1
        tasks = len(agg[hw + "_traces"]) or 1
        rows.append({
            "hardware_code": hw, "task_count": tasks, "turn_count": int(a["turn_count"]),
            "avg_turns_per_task_count": round(a["turn_count"] / tasks, 1),
            "avg_output_tokens_per_turn_count": round(a["output_tokens"] / n),
            "avg_message_tokens_per_turn_count": round(a["message_tokens"] / n),
            "avg_copied_code_tokens_per_turn_count": round(a["copied_code_tokens"] / n),
            "avg_turn_seconds": round(a["seconds"] / n, 2),
        })
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    main(*sys.argv[1:])
