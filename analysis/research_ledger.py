"""The idea pool: what our runs did to the outcome, and what has no run yet.

Edit ``analysis/ideas.csv``, then run this file. It rewrites the Ideas section of
``README.md`` and rebuilds ``analysis/ideas.xlsx``. A direction lives in
``analysis/steering.csv``.

A leaderboard verdict of up or down takes two of our draws and a gap of more than
two tasks. One task on the public score is 1/58. One draw stays a draw. A
notebook's claimed score never becomes the verdict. ``--next`` prints the round
the queue would run. This command does not start a GPU run, a Colab session, or
a submission.
"""
from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
IDEAS_PATH = ROOT / "analysis" / "ideas.csv"
STEERING_PATH = ROOT / "analysis" / "steering.csv"
README_PATH = ROOT / "README.md"
WORKBOOK_PATH = ROOT / "analysis" / "ideas.xlsx"
HTML_PATH = ROOT / "analysis" / "ideas.html"

START = "<!-- ideas:start -->"
END = "<!-- ideas:end -->"

# The leaderboard plan: the public score is about 58 hidden tasks, and a
# difference of one or two tasks is noise.
TASKS_ON_BOARD = 58
NOISE_TASKS = 2

COLUMNS = [
    "idea_id",
    "idea_text",
    "change_text",
    "judge_code",
    "outcome_kind_code",
    "score_before_ratio",
    "score_after_ratio",
    "draw_count",
    "paired_p_value",
    "clear_direction_code",
    "claimed_direction_code",
    "author_draw_text",
    "result_text",
    "evidence_text",
    "source_name",
    "source_url",
    "notebook_idea_id",
    "priority_count",
    "is_gpu_run",
    "is_agent_change",
    "is_pinned",
    "practice_result_text",
    "nlp25_result_text",
    "hard36_result_text",
    "leaderboard_result_text",
    "is_consistent_code",
]

# Workbook: input columns, then verdict_code, then queue_priority_count.
VERDICT_COL = get_column_letter(len(COLUMNS) + 1)  # was V when COLUMNS had 21 fields
QUEUE_COL = get_column_letter(len(COLUMNS) + 2)  # was W

STEERING_COLUMNS = [
    "direction_id",
    "direction_text",
    "rounds_left_count",
    "idea_id",
    "created_at_ts",
]

BLOCKED_GPU = (
    "A Kaggle GPU run stays queued when hours left are at or below the weekly reserve floor "
    "(ADR 0011), or when this command would start one without reading the quota. "
    "Colab is the default; this command does not start a run."
)
UNKNOWN_IDEA = "The top direction names an idea that is not in the pool, so the round cannot follow it."
EMPTY_QUEUE = "The pool has no untested agent change with a queue number."

NOTEBOOKS_READ = (
    "10:15 PM UTC on November 18, 2026 (4:15 PM Central), and the repeat draws at 7:52 PM UTC on "
    "November 21, 2026 (1:52 PM Central)"
)

LABEL = {
    "up": "up",
    "down": "down",
    "no_clear_move": "no clear move",
    "one_draw": "one draw",
    "pending": "waiting on a score",
    "untested": "untested",
    "not_ours": "someone else's run",
}

_INPUT_BLUE = Font(name="Arial", color="0000FF", size=10)
_FORMULA = Font(name="Arial", color="000000", size=10)
_LINK = Font(name="Arial", color="008000", size=10)
_HEADER = Font(name="Arial", bold=True, color="FFFFFF", size=11)
_TITLE = Font(name="Arial", bold=True, size=16, color="1F4E79")
_BODY = Font(name="Arial", size=11)
_HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
_YELLOW = PatternFill("solid", fgColor="FFFF00")
_ZEBRA = PatternFill("solid", fgColor="F7F9FB")
_THIN = Border(
    left=Side(style="thin", color="D0D7DE"),
    right=Side(style="thin", color="D0D7DE"),
    top=Side(style="thin", color="D0D7DE"),
    bottom=Side(style="thin", color="D0D7DE"),
)
_WRAP = Alignment(wrap_text=True, vertical="top")
_LEFT = Alignment(wrap_text=True, vertical="center")


def _num(text) -> float | None:
    if text is None:
        return None
    raw = str(text).strip()
    if raw == "":
        return None
    return float(raw)


def verdict(row: dict, *, tasks: int = TASKS_ON_BOARD, noise_tasks: float = NOISE_TASKS) -> str:
    """The same branches as the workbook's verdict column."""
    if row.get("judge_code", "") != "ours":
        return "not_ours"
    kind = row.get("outcome_kind_code", "")
    if kind in ("", "none"):
        return "untested"
    if kind == "leaderboard":
        after = _num(row.get("score_after_ratio"))
        draws = _num(row.get("draw_count"))
        before = _num(row.get("score_before_ratio"))
        if after is None:
            if draws is not None and draws >= 1:
                return "pending"
            return "untested"
        if before is None or draws is None or draws < 2:
            return "one_draw"
        delta_tasks = abs((after - before) / (1 / tasks))
        if delta_tasks <= noise_tasks:
            return "no_clear_move"
        return "up" if after > before else "down"
    if kind == "paired_test":
        p_value = _num(row.get("paired_p_value"))
        if p_value is None:
            return "untested"
        if p_value > 0.05:
            return "no_clear_move"
        direction = row.get("clear_direction_code", "")
        if direction in ("up", "down"):
            return direction
        return "untested"
    if kind == "trace_count":
        direction = row.get("clear_direction_code", "")
        if direction in ("up", "down", "no_clear_move"):
            return direction
        return "untested"
    return "untested"


def verdict_formula(row_number: int) -> str:
    r = row_number
    return (
        f'=IF(D{r}="","",'
        f'IF(D{r}<>"ours","not_ours",'
        f'IF(E{r}="none","untested",'
        f'IF(E{r}="leaderboard",'
        f'IF(G{r}="",IF(AND(H{r}<>"",H{r}>=1),"pending","untested"),'
        f'IF(OR(F{r}="",H{r}="",H{r}<2),"one_draw",'
        f'IF(ABS((G{r}-F{r})/Rules!$B$4)<=Rules!$B$3,"no_clear_move",'
        f'IF(G{r}>F{r},"up","down")))),'
        f'IF(E{r}="paired_test",'
        f'IF(I{r}="","untested",'
        f'IF(I{r}>0.05,"no_clear_move",'
        f'IF(OR(J{r}="up",J{r}="down"),J{r},"untested"))),'
        f'IF(E{r}="trace_count",'
        f'IF(OR(J{r}="up",J{r}="down",J{r}="no_clear_move"),J{r},"untested"),'
        f'"untested"))))))'
    )


def queue_formula(row_number: int) -> str:
    r = row_number
    return f'=IF(AND(V{r}="untested",T{r}=TRUE,R{r}<>""),R{r},"")'


@dataclass(frozen=True)
class NextRound:
    idea_id: str
    follows: str
    blocked_reason: str


def _pin_key(idea: dict) -> tuple:
    raw = idea.get("priority_count", "").strip()
    if raw == "":
        return (1, 0, idea["idea_id"])
    return (0, -int(raw), idea["idea_id"])


def _blocked(idea: dict | None, owner_gpu_yes: bool) -> str:
    if idea is None:
        return ""
    if str(idea.get("is_gpu_run", "")).strip().lower() == "true" and not owner_gpu_yes:
        return BLOCKED_GPU
    return ""


def next_round(ideas: list[dict], directions: list[dict], *, owner_gpu_yes: bool = False) -> NextRound:
    """Directions with rounds left, newest first, then pins, then the engine queue.

    The round follows that item. A GPU idea stays blocked until ``owner_gpu_yes``.
    """
    active = []
    for direction in directions:
        raw = str(direction.get("rounds_left_count", "")).strip()
        if raw == "" or int(raw) <= 0:
            continue
        active.append(direction)
    active.sort(key=lambda direction: direction.get("created_at_ts", ""), reverse=True)
    by_id = {idea["idea_id"]: idea for idea in ideas}
    if active:
        top = active[0]
        idea_id = str(top.get("idea_id", "")).strip()
        follows = str(top.get("direction_text", "")).strip()
        if idea_id and idea_id not in by_id:
            return NextRound(idea_id, follows, UNKNOWN_IDEA)
        return NextRound(idea_id, follows, _blocked(by_id.get(idea_id), owner_gpu_yes))

    pinned = [idea for idea in ideas if str(idea.get("is_pinned", "")).strip().lower() == "true"]
    if pinned:
        pinned.sort(key=_pin_key)
        idea = pinned[0]
        return NextRound(idea["idea_id"], idea["idea_text"], _blocked(idea, owner_gpu_yes))

    engine = []
    for idea in ideas:
        if verdict(idea) != "untested":
            continue
        if str(idea.get("is_agent_change", "")).strip().lower() != "true":
            continue
        if str(idea.get("priority_count", "")).strip() == "":
            continue
        engine.append(idea)
    if not engine:
        return NextRound("", "", EMPTY_QUEUE)
    engine.sort(key=lambda idea: (-int(idea["priority_count"]), idea["idea_id"]))
    idea = engine[0]
    return NextRound(idea["idea_id"], idea["idea_text"], _blocked(idea, owner_gpu_yes))


def load_csv(path: Path, columns: list[str]) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise SystemExit(f"{path.name} columns are {reader.fieldnames}, expected {columns}")
        rows = []
        for row in reader:
            if not any((row.get(column) or "").strip() for column in columns):
                continue
            rows.append({column: (row.get(column) or "").strip() for column in columns})
    return rows


def load_ideas(path: Path = IDEAS_PATH) -> list[dict]:
    ideas = load_csv(path, COLUMNS)
    ids = [idea["idea_id"] for idea in ideas]
    if len(ids) != len(set(ids)):
        raise SystemExit("idea_id values repeat")
    if any(idea["idea_id"] == "" for idea in ideas):
        raise SystemExit("a row has no idea_id")
    return ideas


def load_directions(path: Path = STEERING_PATH) -> list[dict]:
    return load_csv(path, STEERING_COLUMNS)


def _md(text: str) -> str:
    return " ".join(text.split()).replace("|", "/")


def _groups(ideas: list[dict]) -> dict[str, list[dict]]:
    grouped = {key: [] for key in ("up", "down", "no_clear_move", "one_draw", "pending", "untested")}
    for idea in ideas:
        code = verdict(idea)
        grouped.setdefault(code, []).append(idea)
    for code, rows in grouped.items():
        if code == "untested":
            rows.sort(key=lambda idea: (
                idea["priority_count"] == "",
                -int(idea["priority_count"] or 0),
                idea["idea_id"],
            ))
        else:
            rows.sort(key=lambda idea: idea["idea_text"])
    return grouped


def _table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return "_None._\n"
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_md(cell) for cell in row) + " |")
    return "\n".join(lines) + "\n"


def _cross_set_section(ideas: list[dict]) -> str:
    from ideas_view import markdown_cross_set_block  # type: ignore

    return markdown_cross_set_block(ideas)


def render(ideas: list[dict], directions: list[dict] | None = None) -> str:
    grouped = _groups(ideas)
    nxt = next_round(ideas, directions or [])
    reported = [idea for idea in ideas if idea["claimed_direction_code"] in ("up", "down")]
    reported.sort(key=lambda idea: idea["idea_id"])
    counts = {code: len(grouped.get(code, [])) for code in grouped}
    waiting = nxt.blocked_reason or "The queue has a round it can run."
    up_rows = [[idea["idea_text"], idea["result_text"], idea["source_name"]] for idea in grouped["up"]]
    down_rows = [[idea["idea_text"], idea["result_text"], idea["source_name"]] for idea in grouped["down"]]
    undecided = []
    for code in ("no_clear_move", "one_draw", "pending"):
        for idea in grouped[code]:
            undecided.append([idea["idea_text"], LABEL[code], idea["result_text"], idea["source_name"]])
    untested_rows = []
    for idea in grouped["untested"]:
        gpu = "yes" if idea["is_gpu_run"] == "true" else "—"
        untested_rows.append([
            idea["priority_count"] or "—",
            idea["idea_text"],
            idea["change_text"],
            idea["author_draw_text"] or "—",
            gpu,
        ])
    reported_rows = [
        [idea["idea_text"], idea["author_draw_text"], LABEL[verdict(idea)], idea["source_name"]]
        for idea in reported
    ]
    body = f"""## Ideas

What we might change, what a run of ours did to the measured outcome, and what has no run yet. The rows are [`analysis/ideas.csv`](analysis/ideas.csv). The workbook, with the verdict as a formula, is [`analysis/ideas.xlsx`](analysis/ideas.xlsx). The filterable cross-set view is [`analysis/ideas.html`](analysis/ideas.html). `python analysis/research_ledger.py` rewrites this section, the workbook, and the HTML from the csv.

A leaderboard verdict of up or down takes two of our draws and a gap of more than two tasks. One task on the public score is 1/{TASKS_ON_BOARD}. One draw stays in the table of scores that do not decide. A public notebook's number stays in "Reported by others". The notebooks in [`analysis/public_notebook_ideas.csv`](analysis/public_notebook_ideas.csv) were read at {NOTEBOOKS_READ}.

**{counts["up"]}** moved the measured outcome up. **{counts["down"]}** moved it down. **{counts["no_clear_move"] + counts["one_draw"] + counts["pending"]}** have a measurement that does not decide. **{counts["untested"]}** are untested. **{len(reported)}** carry someone else's directional draw.

{_cross_set_section(ideas)}
### Moves the needle up

The measured outcome is named in the row. Localization and the leaderboard are different outcomes.

{_table(["Idea", "What our run measured", "Source"], up_rows)}
### Moves the needle down

{_table(["Idea", "What our run measured", "Source"], down_rows)}
### Measured, and the score does not decide

{_table(["Idea", "Verdict", "What was measured", "Source"], undecided)}
### Untested

The queue number is the share of failed runs that idea could fix, highest first, after a direction in [`analysis/steering.csv`](analysis/steering.csv) and after anything pinned. A blank queue number is a run we still owe that is not an agent change.

{_table(["Queue", "Idea", "What would change", "Their draw", "Needs a GPU"], untested_rows)}
### Reported by others

Their draw is the number they published. The verdict column is ours.

{_table(["Idea", "Their draw", "Our verdict", "Source"], reported_rows)}
### What the next round would do

Follow **{_md(nxt.follows)}** (`{nxt.idea_id}`). {waiting}
"""
    return f"{START}\n\n{body.rstrip()}\n\n{END}\n"


def update_readme(readme: str, section: str) -> str:
    section = section.rstrip("\n") + "\n"
    if START in readme and END in readme:
        pre, rest = readme.split(START, 1)
        _, post = rest.split(END, 1)
        post = post.lstrip("\n")
        return pre + section + "\n" + post
    heading = "## Where to go next\n"
    if heading not in readme:
        raise SystemExit("README has no 'Where to go next' heading and no ideas markers")
    return readme.replace(heading, section + "\n" + heading, 1)


def _header(ws, titles: list[str]) -> None:
    for index, title in enumerate(titles, start=1):
        cell = ws.cell(1, index, title)
        cell.font = _HEADER
        cell.fill = _HEADER_FILL
        cell.alignment = _LEFT
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(titles))}1"
    ws.row_dimensions[1].height = 22
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    ws.page_setup.horizontalCentered = True
    ws.sheet_view.zoomScale = 110
    ws.oddHeader.left.text = ws.title
    ws.oddFooter.right.text = "Page &P of &N"


def _widths(ws, widths: list[int]) -> None:
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width


def _write_input(cell, value, kind: str) -> None:
    cell.font = _INPUT_BLUE
    cell.alignment = _WRAP
    cell.border = _THIN
    if value is None or value == "":
        cell.value = None
        return
    if kind == "float":
        cell.value = float(value)
        cell.number_format = "0.000"
    elif kind == "int":
        cell.value = int(value)
        cell.number_format = "0"
    elif kind == "bool":
        cell.value = str(value).strip().lower() == "true"
    else:
        cell.value = value


def _formula_cell(cell, formula: str) -> None:
    cell.value = formula
    cell.font = _FORMULA
    cell.alignment = _WRAP
    cell.border = _THIN


def write_workbook(path: Path, ideas: list[dict]) -> None:
    wb = Workbook()
    how = wb.active
    how.title = "How to read"
    _write_how_to_read(how)

    rules = wb.create_sheet("Rules")
    _write_rules(rules)

    sheet = wb.create_sheet("Ideas")
    _header(sheet, COLUMNS + ["verdict_code", "queue_priority_count"])
    kinds = {
        "score_before_ratio": "float",
        "score_after_ratio": "float",
        "draw_count": "int",
        "paired_p_value": "float",
        "priority_count": "int",
        "is_gpu_run": "bool",
        "is_agent_change": "bool",
        "is_pinned": "bool",
    }
    row_of = {}
    for offset, idea in enumerate(ideas):
        excel_row = offset + 2
        row_of[idea["idea_id"]] = excel_row
        for index, column in enumerate(COLUMNS, start=1):
            _write_input(sheet.cell(excel_row, index), idea[column], kinds.get(column, "text"))
            if offset % 2 == 1:
                sheet.cell(excel_row, index).fill = _ZEBRA
        verdict_cell = sheet.cell(excel_row, len(COLUMNS) + 1)
        queue_cell = sheet.cell(excel_row, len(COLUMNS) + 2)
        _formula_cell(verdict_cell, verdict_formula(excel_row))
        _formula_cell(queue_cell, queue_formula(excel_row))
        if offset % 2 == 1:
            verdict_cell.fill = _ZEBRA
            queue_cell.fill = _ZEBRA
        sheet.row_dimensions[excel_row].height = 48
    _widths(sheet, [
        28, 42, 42, 14, 18, 16, 16, 12, 14, 18, 16, 36, 42, 42, 28, 36, 28, 12, 12, 16, 12,
        36, 36, 36, 36, 14, 16, 18,
    ])
    last_col = get_column_letter(len(COLUMNS) + 2)
    sheet.auto_filter.ref = f"A1:{last_col}{len(ideas) + 1}"
    allowed = DataValidation(type="list", formula1='"ours,author,other_team"', allow_blank=False)
    allowed.add(f"D2:D{len(ideas) + 1}")
    sheet.add_data_validation(allowed)
    sheet.freeze_panes = "B2"
    sheet.sheet_properties.tabColor = "1F4E79"

    summary = wb.create_sheet("Summary", 0)
    _write_summary(summary, len(ideas))

    grouped = _groups(ideas)
    _write_slice(wb, "Up", "1B7F4E", grouped["up"], row_of, 'up')
    _write_slice(wb, "Down", "A33B32", grouped["down"], row_of, 'down')
    undecided = grouped["no_clear_move"] + grouped["one_draw"] + grouped["pending"]
    _write_slice(
        wb, "No decision", "8A6A12", undecided, row_of,
        ('no_clear_move', 'one_draw', 'pending'),
    )
    _write_slice(wb, "Untested", "C47B17", grouped["untested"], row_of, 'untested')
    reported = [idea for idea in ideas if idea["claimed_direction_code"] in ("up", "down")]
    reported.sort(key=lambda idea: idea["idea_id"])
    _write_reported(wb, reported, row_of)
    _write_cross_set(wb, ideas)

    how.sheet_view.zoomScale = 120
    summary.sheet_view.zoomScale = 120
    rules.sheet_view.zoomScale = 120
    # Open on the summary: the counts are the first thing to read.
    wb.active = summary
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _write_cross_set(wb, ideas: list[dict]) -> None:
    """Side-by-side Practice / Our 25 / Hard 36 / Leaderboard from CSV cells."""
    from ideas_view import _arrow, build_view_model  # type: ignore

    ws = wb.create_sheet("Cross-set")
    ws.sheet_properties.tabColor = "2563EB"
    headers = [
        "group", "idea_id", "idea_text", "Practice 129", "Our 25", "Hard 36",
        "Leaderboard", "repeats", "hardware",
    ]
    _header(ws, headers)
    _widths(ws, [18, 28, 42, 36, 36, 36, 36, 14, 28])
    model = build_view_model(ideas, [])
    excel_row = 2
    for group_name, rows in model["grouped"].items():
        for row in rows:
            if not row["sets_filled"]:
                continue
            cells = []
            for key in ("practice", "nlp25", "hard36", "leaderboard"):
                c = row["cells"][key]
                if not c["raw"]:
                    cells.append("")
                else:
                    cells.append(f"{c['display']} {_arrow(c['direction'])}".strip())
            hw = ", ".join(row["hardware_badges"])
            values = [
                group_name, row["idea_id"], row["idea_text"],
                cells[0], cells[1], cells[2], cells[3],
                row["repeats"], hw,
            ]
            for index, value in enumerate(values, start=1):
                _write_input(ws.cell(excel_row, index), value, "text")
            ws.row_dimensions[excel_row].height = 36
            excel_row += 1
    note_row = excel_row + 1
    ws.cell(note_row, 1, (
        "Level (→) means within 2 tasks (noise). One set alone cannot confirm a 1–2 task effect. "
        "Kaggle 4xL4 is the competition machine and is slower than Colab A100 — use Kaggle seconds "
        "for the 12-hour estimate. See analysis/ideas.html and analysis/run_hardware.csv."
    )).font = _BODY
    ws.merge_cells(start_row=note_row, start_column=1, end_row=note_row, end_column=9)


def _write_how_to_read(ws) -> None:
    ws.sheet_properties.tabColor = "1F4E79"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.horizontalCentered = True
    ws.oddFooter.right.text = "Page &P of &N"
    lines = [
        (1, "How to read the idea pool", _TITLE),
        (3, "What this is", Font(name="Arial", bold=True, size=13, color="1F4E79")),
        (4, (
            "Every idea we have considered for this competition, including the ones that failed and the ones "
            "with no run. The practice follows the public ResearchForge write-up Manas Joshi posted on the "
            "competition forum (https://www.researchforgehq.com/blog/gemma-4-developer-agent-kaggle-run): keep "
            "the failures on the record, and judge an idea on our own runs. This workbook is our record. It "
            "does not copy that program."
        ), _BODY),
        (6, "What a verdict means", Font(name="Arial", bold=True, size=13, color="1F4E79")),
        (7, "up. A run of ours moved the measured outcome up, and the noise rule allows the call.", _BODY),
        (8, "down. A run of ours moved it down, or a direct check of the idea failed.", _BODY),
        (9, "no clear move. We measured it. The paired test is above 0.05, or the leaderboard gap is two tasks or fewer.", _BODY),
        (10, "one draw. We have one leaderboard score. One score does not accept or reject the idea.", _BODY),
        (11, "pending. The submission is in, and docs/leaderboard-plan.md has no score for it yet.", _BODY),
        (12, "untested. We have no run of this change.", _BODY),
        (13, "not_ours. The row is someone else's result. The formula returns this when judge_code is not ours. This pool's rows are ours.", _BODY),
        (15, "Assumptions", Font(name="Arial", bold=True, size=13, color="1F4E79")),
        (16, (
            "Rules!B2 and Rules!B3 are the assumptions, in yellow: about 58 hidden tasks, and a noise band of "
            "two tasks. Source: docs/leaderboard-plan.md. Rules!B4 is 1/B2, the points for one task. "
            "Identical files have scored up to six tasks apart on that same page, so two tasks is the bar "
            f"for talking about a move, and a single draw still returns one_draw. Ideas!{VERDICT_COL} is the verdict "
            "formula. The blue cells are the csv. Edit analysis/ideas.csv and rerun python analysis/research_ledger.py. "
            "A rebuild writes this file again from the csv."
        ), _BODY),
        (18, "What this workbook does", Font(name="Arial", bold=True, size=13, color="1F4E79")),
        (19, (
            "Summary counts each verdict. Up, Down, No decision and Untested list the rows in that verdict. "
            "Reported lists rows whose claimed_direction_code is up or down: someone else's draw, beside our verdict. "
            "The next round is on Summary. A GPU idea stays queued. This file does not start a run or a submission."
        ), _BODY),
        (21, "Sources", Font(name="Arial", bold=True, size=13, color="1F4E79")),
        (22, (
            "docs/leaderboard-plan.md, docs/findings.md, docs/localization-study.md, the README's run table, "
            f"and analysis/public_notebook_ideas.csv. Those notebooks were read at {NOTEBOOKS_READ}."
        ), _BODY),
    ]
    ws.column_dimensions["A"].width = 128
    for row_number, text, font in lines:
        cell = ws.cell(row_number, 1, text)
        cell.font = font
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[row_number].height = 36 if font == _BODY else 24
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[4].height = 72
    ws.row_dimensions[16].height = 78
    ws.row_dimensions[19].height = 60
    ws.row_dimensions[22].height = 48
    ws.oddHeader.left.text = "How to read"
    ws.print_title_rows = "1:1"
    ws.page_setup.horizontalCentered = True


def _write_rules(ws) -> None:
    ws.sheet_properties.tabColor = "C4A35A"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.horizontalCentered = True
    ws.oddFooter.right.text = "Page &P of &N"
    ws["A1"] = "Rules"
    ws["A1"].font = _TITLE
    labels = [
        (2, "tasks_on_board_count", TASKS_ON_BOARD, "0", True,
         "About 58 hidden tasks. Source: docs/leaderboard-plan.md, the sentence that the public score is about 58 hidden tasks."),
        (3, "noise_task_count", NOISE_TASKS, "0", True,
         "The plan treats a difference of one or two tasks as noise. A gap of two tasks stays no_clear_move. A gap of three tasks can be up or down once there are two draws."),
        (4, "points_per_task_ratio", "=1/B2", "0.000", False,
         "One task, as a share of the public score. Formula: 1/tasks_on_board_count."),
    ]
    ws["A6"] = (
        "These three cells are the whole noise rule. The verdict formula on Ideas reads B3 and B4. "
        "A leaderboard row also needs draw_count of 2 or more before it can return up or down."
    )
    ws["A6"].font = _BODY
    ws["A6"].alignment = _WRAP
    for row_number, label, value, number_format, assumption, note in labels:
        ws.cell(row_number, 1, label).font = Font(name="Arial", bold=True, size=11)
        cell = ws.cell(row_number, 2, value)
        cell.font = _INPUT_BLUE if assumption else _FORMULA
        cell.number_format = number_format
        cell.alignment = _LEFT
        cell.border = _THIN
        if assumption:
            cell.fill = _YELLOW
            cell.comment = Comment(note, "ledger")
        ws.cell(row_number, 3, note).font = _BODY
        ws.cell(row_number, 3).alignment = _WRAP
        ws.row_dimensions[row_number].height = 36
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 88
    ws.row_dimensions[6].height = 36
    ws.freeze_panes = "A2"
    ws.print_title_rows = "1:1"
    ws.oddHeader.left.text = "Rules"


def _write_summary(ws, n_ideas: int) -> None:
    ws.sheet_properties.tabColor = "1F4E79"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.horizontalCentered = True
    ws.oddFooter.right.text = "Page &P of &N"
    ws.oddHeader.left.text = "Summary"
    ws.freeze_panes = "A3"
    ws.print_title_rows = "1:2"
    ws["A1"] = "Idea pool"
    ws["A1"].font = _TITLE
    ws["A2"] = "Counts come from the verdict formula on Ideas. Change a blue input or a yellow rule and these counts follow."
    ws["A2"].font = _BODY
    ws["A2"].alignment = _WRAP
    ws.merge_cells("A2:D2")
    ws["A3"] = "Verdict"
    ws["B3"] = "Ideas"
    for cell in (ws["A3"], ws["B3"]):
        cell.font = _HEADER
        cell.fill = _HEADER_FILL
    codes = ["up", "down", "no_clear_move", "one_draw", "pending", "untested", "not_ours"]
    for offset, code in enumerate(codes):
        row_number = 4 + offset
        ws.cell(row_number, 1, code).font = _BODY
        cell = ws.cell(row_number, 2, f'=COUNTIF(Ideas!{VERDICT_COL}:{VERDICT_COL},A{row_number})')
        cell.font = _LINK
        cell.number_format = "0"
        cell.alignment = _LEFT
    last = 4 + len(codes) - 1
    total_row = last + 1
    ws.cell(total_row, 1, "ideas on the sheet").font = Font(name="Arial", bold=True, size=11)
    total = ws.cell(total_row, 2, f"=SUM(B4:B{last})")
    total.font = Font(name="Arial", bold=True, size=11, color="008000")
    total.number_format = "0"
    check_row = total_row + 1
    ws.cell(check_row, 1, "rows in the csv").font = _BODY
    check = ws.cell(check_row, 2, n_ideas)
    check.font = _INPUT_BLUE
    check.fill = _YELLOW
    check.number_format = "0"
    check.comment = Comment(
        "Written by analysis/research_ledger.py from the csv row count. The cell above should equal it.",
        "ledger",
    )
    match_row = check_row + 1
    ws.cell(match_row, 1, "counts match the csv").font = _BODY
    match = ws.cell(match_row, 2, f'=IF(B{total_row}=B{check_row},"yes","the verdict counts and the csv row count differ")')
    match.font = _FORMULA

    claim_row = match_row + 2
    ws.cell(claim_row, 1, "directional draws from other people").font = _BODY
    claim = ws.cell(claim_row, 2, '=COUNTIF(Ideas!K:K,"up")+COUNTIF(Ideas!K:K,"down")')
    claim.font = _LINK
    claim.number_format = "0"

    next_row = claim_row + 2
    ws.cell(next_row, 1, "next queue number").font = Font(name="Arial", bold=True, size=11)
    nxt = ws.cell(
        next_row, 2,
        f'=_xlfn.MINIFS(Ideas!{QUEUE_COL}2:{QUEUE_COL}500,Ideas!{QUEUE_COL}2:{QUEUE_COL}500,">0")',
    )
    nxt.font = _LINK
    nxt.number_format = "0"
    ws.cell(next_row + 1, 1, "next idea").font = Font(name="Arial", bold=True, size=11)
    idea_id = ws.cell(
        next_row + 1, 2, f"=INDEX(Ideas!A:A,MATCH(B{next_row},Ideas!{QUEUE_COL}:{QUEUE_COL},0))"
    )
    idea_id.font = _LINK
    name = ws.cell(
        next_row + 1, 3, f"=INDEX(Ideas!B:B,MATCH(B{next_row},Ideas!{QUEUE_COL}:{QUEUE_COL},0))"
    )
    name.font = _LINK
    ws.cell(next_row + 2, 1, "how a GPU idea is treated").font = _BODY
    ws.cell(next_row + 2, 2, BLOCKED_GPU).font = _BODY
    ws.merge_cells(start_row=next_row + 2, start_column=2, end_row=next_row + 2, end_column=4)

    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 56
    ws.column_dimensions["D"].width = 28
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 32
    ws.row_dimensions[next_row + 2].height = 36
    for row_number in range(4, match_row + 1):
        ws.cell(row_number, 1).border = _THIN
        ws.cell(row_number, 2).border = _THIN
        ws.cell(row_number, 1).alignment = _LEFT
        ws.cell(row_number, 2).alignment = _LEFT


def _slice_belongs(code_or_codes) -> str:
    if isinstance(code_or_codes, str):
        return f'Ideas!{VERDICT_COL}{{row}}="{code_or_codes}"'
    return "OR(" + ",".join(f'Ideas!{VERDICT_COL}{{row}}="{code}"' for code in code_or_codes) + ")"


def _write_slice(wb, title: str, color: str, ideas: list[dict], row_of: dict, belongs) -> None:
    ws = wb.create_sheet(title)
    ws.sheet_properties.tabColor = color
    headers = ["idea_id", "idea_text", "result_text", "evidence_text", "source_name", "verdict_code", "still_on_this_sheet"]
    _header(ws, headers)
    _widths(ws, [28, 42, 55, 55, 32, 18, 28])
    if not ideas:
        ws["A2"] = "None"
        ws["A2"].font = _BODY
        return
    predicate = _slice_belongs(belongs)
    for offset, idea in enumerate(ideas):
        excel_row = offset + 2
        source = row_of[idea["idea_id"]]
        refs = [
            f"=Ideas!A{source}",
            f"=Ideas!B{source}",
            f"=Ideas!M{source}",
            f"=Ideas!N{source}",
            f"=Ideas!O{source}",
            f"=Ideas!{VERDICT_COL}{source}",
            f'=IF({predicate.format(row=source)},"yes","this row moved")',
        ]
        for index, formula in enumerate(refs, start=1):
            _formula_cell(ws.cell(excel_row, index), formula)
            ws.cell(excel_row, index).font = _LINK
        ws.row_dimensions[excel_row].height = 48
    ws.auto_filter.ref = f"A1:G{len(ideas) + 1}"


def _write_reported(wb, ideas: list[dict], row_of: dict) -> None:
    ws = wb.create_sheet("Reported")
    ws.sheet_properties.tabColor = "2F5496"
    headers = ["idea_id", "idea_text", "author_draw_text", "claimed_direction_code", "our_verdict_code", "source_name"]
    _header(ws, headers)
    _widths(ws, [28, 42, 55, 22, 20, 32])
    for offset, idea in enumerate(ideas):
        excel_row = offset + 2
        source = row_of[idea["idea_id"]]
        refs = [
            f"=Ideas!A{source}",
            f"=Ideas!B{source}",
            f"=Ideas!L{source}",
            f"=Ideas!K{source}",
            f"=Ideas!{VERDICT_COL}{source}",
            f"=Ideas!O{source}",
        ]
        for index, formula in enumerate(refs, start=1):
            _formula_cell(ws.cell(excel_row, index), formula)
            ws.cell(excel_row, index).font = _LINK
        ws.row_dimensions[excel_row].height = 36
    last = max(len(ideas), 1)
    ws.auto_filter.ref = f"A1:F{last + 1}"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ideas = load_ideas()
    directions = load_directions()
    nxt = next_round(ideas, directions)
    if "--next" in argv:
        print(f"Next: {nxt.idea_id}")
        print(f"Follow: {nxt.follows}")
        if nxt.blocked_reason:
            print(f"Waiting: {nxt.blocked_reason}")
        return 0
    README_PATH.write_text(update_readme(README_PATH.read_text(), render(ideas, directions)))
    write_workbook(WORKBOOK_PATH, ideas)
    from ideas_view import load_hardware_csv, write_html  # type: ignore

    write_html(ideas, load_hardware_csv(), HTML_PATH)
    print(f"Wrote {len(ideas)} ideas. Next: {nxt.idea_id}.")
    print(f"Interface: {HTML_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
