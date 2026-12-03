"""#116: cross-set ideas view from existing CSV cells (no recompute).

Reads ``analysis/ideas.csv`` set columns and ``analysis/run_hardware.csv``.
Writes ``analysis/ideas.html``. Used by ``research_ledger.py`` and ResearchForge.

    python analysis/ideas_view.py
"""
from __future__ import annotations

import csv
import html as html_lib
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDEAS_PATH = ROOT / "analysis" / "ideas.csv"
HARDWARE_PATH = ROOT / "analysis" / "run_hardware.csv"
HTML_PATH = ROOT / "analysis" / "ideas.html"

TASKS_ON_BOARD = 58
NOISE_TASKS = 2.0

SET_SPECS = [
    ("practice", "practice_result_text", "Practice 129"),
    ("nlp25", "nlp25_result_text", "Our 25"),
    ("hard36", "hard36_result_text", "Hard 36"),
    ("leaderboard", "leaderboard_result_text", "Leaderboard"),
]

HARDWARE_NAMES = {
    "kaggle_4xl4": "Kaggle 4xL4",
    "colab_a100": "Colab A100",
    "colab_l4": "Colab L4",
    "modal_a100": "Modal",
}

_SOLVE_PAIR = re.compile(
    r"(?P<bs>\d+)\s*/\s*(?P<bt>\d+)\s*->\s*(?P<cs>\d+)\s*/\s*(?P<ct>\d+)"
)
_SCORE_PAIR = re.compile(
    r"(?P<bs>0\.\d+)\s*->\s*(?P<cs>0\.\d+)"
)
_HW_CODE = re.compile(
    r"\b(kaggle_4xl4|colab_a100|colab_l4|modal_a100|unknown)\b"
)


def direction_from_delta(delta: float | None) -> str:
    if delta is None:
        return ""
    if abs(delta) <= NOISE_TASKS:
        return "level"
    return "up" if delta > 0 else "down"


def hardware_badge_name(code: str) -> str:
    return HARDWARE_NAMES.get((code or "").strip(), "")


def repeats_label(code: str) -> str:
    return {
        "yes": "Yes",
        "no": "Mixed",
        "one_set": "One set only",
    }.get((code or "").strip(), "")


def group_label(verdict_code: str) -> str:
    if verdict_code == "up":
        return "Helped"
    if verdict_code == "down":
        return "Didn't help"
    if verdict_code in {"no_clear_move", "one_draw", "pending"}:
        return "No difference shown"
    return "Untested"


def sort_key(row: dict) -> tuple:
    try:
        pri = int(str(row.get("priority_count") or "").strip() or -1)
    except ValueError:
        pri = -1
    return (-int(row.get("sets_filled") or 0), -pri, str(row.get("idea_id") or ""))


def parse_set_cell(text: str) -> dict:
    raw = (text or "").strip()
    out = {
        "raw": raw,
        "display": "",
        "direction": "",
        "hardware_codes": [],
        "hardware_badges": [],
    }
    if not raw:
        return out
    # Short display: everything before the first " (" if present, else full
    out["display"] = raw.split(" (", 1)[0].strip() if " (" in raw else raw
    codes = _HW_CODE.findall(raw)
    # Prefer known GPUs over unknown for badges
    seen = []
    for code in codes:
        if code == "unknown":
            continue
        if code not in seen:
            seen.append(code)
    out["hardware_codes"] = seen or (["unknown"] if "unknown" in codes else [])
    out["hardware_badges"] = [hardware_badge_name(c) for c in seen if hardware_badge_name(c)]

    if raw.lower().startswith("unfinished"):
        out["display"] = raw.split(";", 1)[0].strip() if ";" in raw else raw
        out["direction"] = ""  # unfinished: no arrow, does not count for Repeats
        return out
    m = _SOLVE_PAIR.search(raw)
    if m:
        # Require equal denominators (same tasks).
        if int(m.group("bt")) != int(m.group("ct")):
            out["direction"] = ""
            return out
        delta = int(m.group("cs")) - int(m.group("bs"))
        out["direction"] = direction_from_delta(float(delta))
        return out
    m = _SCORE_PAIR.search(raw)
    if m:
        before = float(m.group("bs"))
        after = float(m.group("cs"))
        delta_tasks = (after - before) / (1.0 / TASKS_ON_BOARD)
        out["direction"] = direction_from_delta(delta_tasks)
        return out
    return out


def _verdict_for_idea(idea: dict) -> str:
    # Local import to avoid a circular import at module load in tests.
    import sys

    sys.path.insert(0, str(ROOT / "analysis"))
    from research_ledger import verdict  # type: ignore

    return verdict(idea)


def idea_view_row(idea: dict) -> dict:
    cells = {}
    filled = 0
    all_hw: list[str] = []
    for key, col, title in SET_SPECS:
        parsed = parse_set_cell(idea.get(col) or "")
        cells[key] = {**parsed, "title": title}
        if parsed["raw"]:
            filled += 1
        all_hw.extend(parsed["hardware_badges"])
    code = _verdict_for_idea(idea)
    return {
        "idea_id": idea.get("idea_id") or "",
        "idea_text": idea.get("idea_text") or "",
        "change_text": idea.get("change_text") or "",
        "result_text": idea.get("result_text") or "",
        "verdict": code,
        "group": group_label(code),
        "repeats": repeats_label(idea.get("is_consistent_code") or ""),
        "repeats_code": (idea.get("is_consistent_code") or "").strip(),
        "priority_count": idea.get("priority_count") or "",
        "sets_filled": filled,
        "cells": cells,
        "hardware_badges": sorted(set(all_hw)),
    }


def hardware_panel(rows: list[dict]) -> dict:
    by_hw: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        code = (row.get("hardware_code") or "unknown").strip() or "unknown"
        by_hw[code].append(row)

    panels = []
    for code in sorted(by_hw, key=lambda c: (c == "unknown", c)):
        items = by_hw[code]
        avgs = [float(r["avg_task_seconds"]) for r in items if r.get("avg_task_seconds") not in ("", None)]
        p90s = [float(r["p90_task_seconds"]) for r in items if r.get("p90_task_seconds") not in ("", None)]
        panels.append({
            "code": code,
            "name": hardware_badge_name(code) or code,
            "run_count": len(items),
            "runs": [
                {
                    "run_label": r.get("run_label") or "",
                    "solved": r.get("solved_count") or "",
                    "tasks": r.get("task_count") or "",
                    "avg": r.get("avg_task_seconds") or "",
                    "p90": r.get("p90_task_seconds") or "",
                }
                for r in sorted(items, key=lambda x: x.get("run_label") or "")
            ],
            "avg_task_seconds": round(sum(avgs) / len(avgs), 1) if avgs else "",
            "p90_task_seconds": round(sorted(p90s)[int(0.9 * (len(p90s) - 1))] if p90s else 0, 1) if p90s else "",
        })

    by_label = {r.get("run_label"): r for r in rows}
    a = by_label.get("c31be8-hard36")
    k = by_label.get("k-c31be8-hard36")
    comparison = None
    if a and k:
        comparison = {
            "a100_solved": a.get("solved_count"),
            "a100_tasks": a.get("task_count"),
            "a100_avg": a.get("avg_task_seconds"),
            "a100_p90": a.get("p90_task_seconds"),
            "kaggle_solved": k.get("solved_count"),
            "kaggle_tasks": k.get("task_count"),
            "kaggle_avg": k.get("avg_task_seconds"),
            "kaggle_p90": k.get("p90_task_seconds"),
        }
    return {"by_hardware": panels, "hard36_comparison": comparison}


def build_view_model(ideas: list[dict], hardware_rows: list[dict]) -> dict:
    rows = [idea_view_row(idea) for idea in ideas]
    rows.sort(key=sort_key)
    groups = ["Helped", "No difference shown", "Didn't help", "Untested"]
    grouped = {g: [r for r in rows if r["group"] == g] for g in groups}
    return {
        "rows": rows,
        "grouped": grouped,
        "hardware": hardware_panel(hardware_rows),
        "legend": {
            "level": (
                "Level (grey) means the change is within 2 tasks — that is noise on these "
                "set sizes, so we do not call it up or down."
            ),
            "one_set": (
                "One set alone cannot confirm a 1–2 task effect. Look for the same direction "
                "on another set before trusting a small move."
            ),
            "kaggle": (
                "Kaggle's 4 L4s are the competition's machines and are slower per task than "
                "Colab's A100, so the 12-hour estimate uses Kaggle seconds."
            ),
        },
    }


def _arrow(direction: str) -> str:
    return {"up": "↑", "down": "↓", "level": "→"}.get(direction, "")


def _esc(value) -> str:
    return html_lib.escape("" if value is None else str(value))


def build_html(ideas: list[dict], hardware_rows: list[dict]) -> str:
    model = build_view_model(ideas, hardware_rows)
    # Escape </ so a string cannot close the script tag early.
    data_json = json.dumps(model, ensure_ascii=False).replace("<", "\\u003c")
    # Keep HTML readable: CSS uses few colors (green / grey / red for arrows only).
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Ideas · cross-set results</title>
<style>
:root {{
  --bg: #fafafa; --ink: #1a1a1a; --muted: #5c5c5c; --card: #ffffff;
  --line: #d8d8d8; --up: #1b7f4a; --down: #b42318; --level: #6b6b6b;
  --chip: #efefef; --focus: #2563eb;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
  color: var(--ink); background: var(--bg); }}
header, .wrap {{ max-width: 1100px; margin: 0 auto; padding: 1rem 1rem 0; }}
h1 {{ margin: 0 0 0.35rem; font-size: 1.45rem; font-weight: 700; }}
.sub, .legend {{ color: var(--muted); font-size: 0.92rem; }}
.legend {{ background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: 0.75rem 1rem; margin: 0.75rem 0 1rem; }}
.legend p {{ margin: 0.35rem 0; }}
.toolbar {{ display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center;
  margin: 0.5rem 0 1rem; }}
select {{ font: inherit; padding: 0.4rem 0.55rem; border: 1px solid var(--line);
  border-radius: 6px; background: var(--card); }}
label.chip {{ display: inline-flex; gap: 0.35rem; align-items: center; background: var(--chip);
  border-radius: 999px; padding: 0.25rem 0.65rem; font-size: 0.85rem; }}
.group {{ margin: 0 0 1.25rem; }}
.group h2 {{ margin: 0 0 0.5rem; font-size: 1.05rem; }}
.card {{ background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: 0.75rem 0.85rem; margin: 0 0 0.55rem; }}
.card h3 {{ margin: 0 0 0.25rem; font-size: 1rem; font-weight: 600; }}
.meta {{ color: var(--muted); font-size: 0.85rem; margin-bottom: 0.45rem; }}
.grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0.4rem; }}
@media (max-width: 720px) {{
  .grid {{ grid-template-columns: 1fr 1fr; }}
}}
.cell {{ border: 1px solid var(--line); border-radius: 6px; padding: 0.45rem 0.5rem;
  min-height: 4.2rem; background: #fcfcfc; }}
.cell .set {{ font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.03em;
  color: var(--muted); margin-bottom: 0.2rem; }}
.cell .pair {{ font-size: 0.88rem; word-break: break-word; }}
.arrow {{ font-weight: 700; margin-left: 0.2rem; }}
.arrow.up {{ color: var(--up); }}
.arrow.down {{ color: var(--down); }}
.arrow.level {{ color: var(--level); }}
.badges {{ display: flex; flex-wrap: wrap; gap: 0.25rem; margin-top: 0.3rem; }}
.badge {{ font-size: 0.72rem; background: var(--chip); border-radius: 4px;
  padding: 0.1rem 0.35rem; }}
.repeats {{ font-size: 0.85rem; margin-top: 0.45rem; }}
.panel {{ background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: 0.85rem 1rem; margin: 1rem 0 2rem; }}
.panel h2 {{ margin: 0 0 0.5rem; font-size: 1.05rem; }}
.panel table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
.panel th, .panel td {{ text-align: left; padding: 0.3rem 0.4rem; border-bottom: 1px solid var(--line);
  vertical-align: top; }}
.hide {{ display: none !important; }}
code {{ font-size: 0.85em; }}
</style>
</head>
<body>
<header>
  <h1>Ideas · does the result repeat?</h1>
  <p class="sub">From <code>analysis/ideas.csv</code> and <code>analysis/run_hardware.csv</code>.
  Rebuild with <code>python analysis/research_ledger.py</code>.</p>
  <div class="legend">
    <p><strong>Level</strong> (grey arrow): a difference of 2 tasks or less is noise on these sizes.</p>
    <p><strong>One set only</strong> cannot confirm a 1–2 task effect — check another set.</p>
    <p>{_esc(model["legend"]["kaggle"])}</p>
  </div>
</header>
<div class="wrap">
  <div class="toolbar">
    <label>Task set
      <select id="f-set" aria-label="Filter by task set">
        <option value="">All sets</option>
        <option value="practice">Practice 129</option>
        <option value="nlp25">Our 25</option>
        <option value="hard36">Hard 36</option>
        <option value="leaderboard">Leaderboard</option>
      </select>
    </label>
    <label>Hardware
      <select id="f-hw" aria-label="Filter by hardware">
        <option value="">All hardware</option>
        <option value="Kaggle 4xL4">Kaggle 4xL4</option>
        <option value="Colab A100">Colab A100</option>
        <option value="Colab L4">Colab L4</option>
        <option value="Modal">Modal</option>
      </select>
    </label>
    <label class="chip"><input type="checkbox" id="f-multi"/> Only ideas with results on 2 or more sets</label>
    <span class="sub" id="count"></span>
  </div>
  <div id="groups"></div>
  <section class="panel" id="hardware-panel">
    <h2>Hardware</h2>
    <p class="sub">{_esc(model["legend"]["kaggle"])}</p>
    <div id="hw-body"></div>
  </section>
</div>
<script type="application/json" id="data">{data_json}</script>
<script>
const DATA = JSON.parse(document.getElementById("data").textContent);
const SETS = [
  ["practice", "Practice 129"],
  ["nlp25", "Our 25"],
  ["hard36", "Hard 36"],
  ["leaderboard", "Leaderboard"],
];
function esc(s) {{
  return String(s ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
}}
function arrow(d) {{
  if (d === "up") return '<span class="arrow up" title="up">↑</span>';
  if (d === "down") return '<span class="arrow down" title="down">↓</span>';
  if (d === "level") return '<span class="arrow level" title="level (within 2 tasks)">→</span>';
  return "";
}}
function cellHtml(key, title, cell) {{
  const badges = (cell.hardware_badges || []).map(b => `<span class="badge">${{esc(b)}}</span>`).join("");
  const pair = cell.display ? esc(cell.display) + arrow(cell.direction) : '<span class="sub">—</span>';
  const hwAttr = (cell.hardware_badges || []).join("|");
  return `<div class="cell" data-set="${{key}}" data-hardware="${{esc(hwAttr)}}">
    <div class="set">${{esc(title)}}</div>
    <div class="pair">${{pair}}</div>
    <div class="badges">${{badges}}</div>
  </div>`;
}}
function cardHtml(row) {{
  const cells = SETS.map(([k, t]) => cellHtml(k, t, row.cells[k] || {{}})).join("");
  const setsAttr = SETS.filter(([k]) => (row.cells[k] || {{}}).raw).map(([k]) => k).join("|");
  const hwAttr = (row.hardware_badges || []).join("|");
  const repeats = row.repeats ? `<div class="repeats"><strong>Repeats?</strong> ${{esc(row.repeats)}}</div>` : "";
  return `<article class="card" data-sets="${{setsAttr}}" data-hardware="${{esc(hwAttr)}}" data-filled="${{row.sets_filled}}">
    <h3>${{esc(row.idea_text)}}</h3>
    <div class="meta"><code>${{esc(row.idea_id)}}</code>${{row.priority_count ? ` · queue ${{esc(row.priority_count)}}` : ""}}</div>
    <div class="grid">${{cells}}</div>
    ${{repeats}}
  </article>`;
}}
function render() {{
  const setF = document.getElementById("f-set").value;
  const hwF = document.getElementById("f-hw").value;
  const multi = document.getElementById("f-multi").checked;
  const root = document.getElementById("groups");
  let shown = 0, total = 0;
  let html = "";
  for (const [name, list] of Object.entries(DATA.grouped)) {{
    const cards = [];
    for (const row of list) {{
      total += 1;
      if (multi && row.sets_filled < 2) continue;
      if (setF && !(row.cells[setF] && row.cells[setF].raw)) continue;
      if (hwF && !(row.hardware_badges || []).includes(hwF)) continue;
      shown += 1;
      cards.push(cardHtml(row));
    }}
    if (!cards.length) continue;
    html += `<section class="group"><h2>${{esc(name)}} <span class="sub">(${{cards.length}})</span></h2>${{cards.join("")}}</section>`;
  }}
  root.innerHTML = html || `<p class="sub">No ideas match these filters.</p>`;
  document.getElementById("count").textContent = shown + " shown";
}}
function renderHardware() {{
  const hw = DATA.hardware || {{}};
  let h = "";
  const cmp = hw.hard36_comparison;
  if (cmp) {{
    h += `<p><strong>Same agent on Hard 36:</strong> Colab A100 solved ${{esc(cmp.a100_solved)}} of ${{esc(cmp.a100_tasks)}}
      (avg ${{esc(cmp.a100_avg)}} s, p90 ${{esc(cmp.a100_p90)}} s) against Kaggle 4xL4 solved ${{esc(cmp.kaggle_solved)}} of ${{esc(cmp.kaggle_tasks)}}
      (avg ${{esc(cmp.kaggle_avg)}} s, p90 ${{esc(cmp.kaggle_p90)}} s).</p>`;
  }}
  for (const panel of (hw.by_hardware || [])) {{
    if (panel.code === "unknown") continue;
    h += `<h3 style="margin:0.8rem 0 0.35rem;font-size:0.95rem">${{esc(panel.name)}} · ${{panel.run_count}} runs
      · avg ${{esc(panel.avg_task_seconds)}} s · p90 ${{esc(panel.p90_task_seconds)}} s</h3>`;
    h += `<table><thead><tr><th>Run</th><th>Solved</th><th>Avg s</th><th>p90 s</th></tr></thead><tbody>`;
    for (const r of panel.runs.slice(0, 12)) {{
      h += `<tr><td><code>${{esc(r.run_label)}}</code></td><td>${{esc(r.solved)}}/${{esc(r.tasks)}}</td>
        <td>${{esc(r.avg)}}</td><td>${{esc(r.p90)}}</td></tr>`;
    }}
    if (panel.runs.length > 12) h += `<tr><td colspan="4" class="sub">… ${{panel.runs.length - 12}} more</td></tr>`;
    h += `</tbody></table>`;
  }}
  document.getElementById("hw-body").innerHTML = h;
}}
["f-set","f-hw","f-multi"].forEach(id => document.getElementById(id).addEventListener("input", render));
render(); renderHardware();
</script>
</body>
</html>
"""


def markdown_cross_set_block(ideas: list[dict]) -> str:
    """Compact README tables: one table per verdict group with four set columns."""
    model = build_view_model(ideas, [])
    lines = [
        "### Across task sets",
        "",
        "Each idea below shows Practice 129 | Our 25 | Hard 36 | Leaderboard when a run exists. "
        "↑ up, → level (within 2 tasks), ↓ down. "
        "`analysis/ideas.html` has hardware badges, filters, and the Hardware panel. "
        "Source columns are on `analysis/ideas.csv`; timings on `analysis/run_hardware.csv`.",
        "",
    ]
    for group_name, rows in model["grouped"].items():
        with_sets = [r for r in rows if r["sets_filled"]]
        if not with_sets:
            continue
        lines.append(f"#### {group_name}")
        lines.append("")
        lines.append("| Idea | Practice 129 | Our 25 | Hard 36 | Leaderboard | Repeats? |")
        lines.append("|---|---|---|---|---|---|")
        for row in with_sets:
            cells = []
            for key, _, _ in SET_SPECS:
                c = row["cells"][key]
                if not c["raw"]:
                    cells.append("—")
                else:
                    arrow = _arrow(c["direction"])
                    cells.append(f"{c['display']} {arrow}".strip())
            lines.append(
                "| {idea} | {p} | {n} | {h} | {l} | {r} |".format(
                    idea=row["idea_text"].replace("|", "/"),
                    p=cells[0].replace("|", "/"),
                    n=cells[1].replace("|", "/"),
                    h=cells[2].replace("|", "/"),
                    l=cells[3].replace("|", "/"),
                    r=row["repeats"] or "—",
                )
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_html(
    ideas: list[dict],
    hardware_rows: list[dict] | None = None,
    path: Path = HTML_PATH,
) -> Path:
    if hardware_rows is None:
        hardware_rows = load_hardware_csv()
    path.write_text(build_html(ideas, hardware_rows), encoding="utf-8")
    return path


def load_hardware_csv(path: Path = HARDWARE_PATH) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_ideas_csv(path: Path = IDEAS_PATH) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main(argv=None) -> int:
    ideas = load_ideas_csv()
    hardware = load_hardware_csv()
    out = write_html(ideas, hardware)
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
