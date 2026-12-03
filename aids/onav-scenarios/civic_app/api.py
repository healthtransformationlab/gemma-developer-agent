"""The HTTP API."""
from fastapi import FastAPI, HTTPException, Query

from .dates import meeting_date_from_title
from .models import FinanceRecord

app = FastAPI(title="civic_app")
_RECORDS: list[FinanceRecord] = []


@app.get("/meetings/date")
def meeting_date(title: str = Query(..., min_length=1)):
    """The date a meeting title names; 422 when it names none."""
    date = meeting_date_from_title(title)
    if date is None:
        raise HTTPException(status_code=422, detail="no date in title")
    return {"date": date.isoformat()}


@app.post("/finance", status_code=201)
def add_finance(record: FinanceRecord):
    _RECORDS.append(record)
    return record


@app.get("/finance/{jurisdiction_id}")
def list_finance(jurisdiction_id: str, fiscal_year: str | None = None):
    """Records for a jurisdiction, optionally for one fiscal year."""
    return [r for r in _RECORDS if r.jurisdiction_id == jurisdiction_id
            and (fiscal_year is None or r.fiscal_year == fiscal_year)]
