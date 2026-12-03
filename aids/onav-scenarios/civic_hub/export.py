"""Exports of meetings: CSV, JSON and a console table."""
import csv
import io
import json

from rich.console import Console
from rich.table import Table

from .meetings import Meeting

CSV_COLUMNS = ["fips", "date", "title", "agenda_item_count"]


def to_csv(meetings: list[Meeting]) -> str:
    """One row per meeting, oldest first (then by FIPS), after a header row of CSV_COLUMNS."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for m in sorted(meetings, key=lambda m: (m.date, m.fips)):
        writer.writerow([m.fips, m.date.isoformat(), m.title, len(m.agenda)])
    return out.getvalue()


def to_json(meetings: list[Meeting]) -> str:
    return json.dumps([m.model_dump(mode="json") for m in meetings])


def meetings_table(meetings: list[Meeting]) -> Table:
    """Date, FIPS, title and number of agenda items, oldest first, then a totals row in its own section."""
    table = Table(title="Meetings")
    for column in ("Date", "FIPS", "Title", "Items"):
        table.add_column(column)
    for m in sorted(meetings, key=lambda m: m.date):
        table.add_row(m.date.isoformat(), m.fips, m.title, str(len(m.agenda)))
    table.add_section()
    table.add_row("Total", "", f"{len(meetings)} meetings", str(sum(len(m.agenda) for m in meetings)))
    return table


def render_meetings(meetings: list[Meeting]) -> str:
    """meetings_table as plain text, 100 columns wide."""
    console = Console(record=True, width=100)
    console.print(meetings_table(meetings))
    return console.export_text()
