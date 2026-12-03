"""A console report with rich."""
from rich.console import Console
from rich.table import Table


def budget_table(rows: list[dict]) -> Table:
    """A table of jurisdiction, year and amount; a missing amount shows as a dash."""
    table = Table(title="Budgets")
    for column in ("Jurisdiction", "Year", "Amount (USD)"):
        table.add_column(column)
    for row in rows:
        amount = row.get("amount_usd")
        table.add_row(str(row["jurisdiction_id"]), str(row["fiscal_year"]),
                      "-" if amount is None else f"{amount:,.0f}")
    return table


def render(rows: list[dict]) -> str:
    console = Console(record=True, width=80)
    console.print(budget_table(rows))
    return console.export_text()
