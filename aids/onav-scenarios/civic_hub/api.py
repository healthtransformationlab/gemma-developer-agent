"""The hub's HTTP API."""
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import PlainTextResponse

from .export import to_csv
from .jurisdictions import Registry
from .meetings import Meeting

app = FastAPI(title="civic_hub")
REGISTRY = Registry()
MEETINGS: list[Meeting] = []


def paginate(items: list, limit: int, offset: int, response: Response) -> list:
    """One page of items; the total count goes in an X-Total-Count header."""
    response.headers["X-Total-Count"] = str(len(items))
    return items[offset:offset + limit]


@app.get("/jurisdictions")
def list_jurisdictions(response: Response, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    return paginate(REGISTRY.all(), limit, offset, response)


@app.get("/jurisdictions/search")
def search_jurisdictions(q: str = Query(..., min_length=1)):
    return REGISTRY.search(q)


@app.get("/jurisdictions/{fips}")
def get_jurisdiction(fips: str):
    jurisdiction = REGISTRY.get(fips)
    if jurisdiction is None:
        raise HTTPException(status_code=404, detail="no such jurisdiction")
    return jurisdiction


@app.get("/jurisdictions/{fips}/meetings")
def list_meetings(fips: str, response: Response, limit: int = Query(50, ge=1, le=500),
                  offset: int = Query(0, ge=0)):
    found = sorted((m for m in MEETINGS if m.fips == fips.zfill(5)), key=lambda m: m.date)
    return paginate(found, limit, offset, response)


@app.get("/meetings.csv", response_class=PlainTextResponse)
def meetings_csv():
    return PlainTextResponse(to_csv(MEETINGS), media_type="text/csv")
