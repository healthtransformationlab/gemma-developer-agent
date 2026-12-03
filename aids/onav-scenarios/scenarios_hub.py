"""The second set of scenarios (#15): bugs put into civic_hub, of the kinds both agents fail on the practice tasks.
Seven fixes add a new public name that the test calls, several touch two or more places, and seven statements are 25
words or fewer. Statements name every public name a test uses, as the competition's hidden statements were edited to
give what is needed. "source" names the kind of open-navigator change it imitates. Aid only (README.md): never a
finding, never evidence for one."""

_API = "civic_hub/api.py"
_EXPORT = "civic_hub/export.py"
_JUR = "civic_hub/jurisdictions.py"
_MEET = "civic_hub/meetings.py"
_SYNC = "civic_hub/sync.py"
_DOCS = "civic_hub/documents.py"
_CACHE = "civic_hub/cache.py"

SCENARIOS_HUB = [
    dict(
        slug="paginate_lists",
        source="feat(api): page the jurisdiction and meeting lists",
        statement="GET /jurisdictions and GET /jurisdictions/{fips}/meetings return everything at once. Add limit "
                  "(default 50, 1 to 500) and offset (default 0) query parameters to both, and send the total count "
                  "in an X-Total-Count header. Put the slicing in a helper, paginate(items, limit, offset, response), "
                  "in civic_hub/api.py.",
        new_names=["paginate"],
        max_added_lines=40,
        bugs=[
            (_API, "from fastapi import FastAPI, HTTPException, Query, Response\n",
             "from fastapi import FastAPI, HTTPException, Query\n"),
            (_API, '''def paginate(items: list, limit: int, offset: int, response: Response) -> list:
    """One page of items; the total count goes in an X-Total-Count header."""
    response.headers["X-Total-Count"] = str(len(items))
    return items[offset:offset + limit]


''', ""),
            (_API, '''def list_jurisdictions(response: Response, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    return paginate(REGISTRY.all(), limit, offset, response)
''', '''def list_jurisdictions():
    return REGISTRY.all()
'''),
            (_API, '''def list_meetings(fips: str, response: Response, limit: int = Query(50, ge=1, le=500),
                  offset: int = Query(0, ge=0)):
    found = sorted((m for m in MEETINGS if m.fips == fips.zfill(5)), key=lambda m: m.date)
    return paginate(found, limit, offset, response)
''', '''def list_meetings(fips: str):
    return sorted((m for m in MEETINGS if m.fips == fips.zfill(5)), key=lambda m: m.date)
'''),
        ],
        test="test_paginate_lists.py",
        test_code='''import datetime as dt

from fastapi import Response
from fastapi.testclient import TestClient

from civic_hub import api
from civic_hub.api import paginate
from civic_hub.jurisdictions import Jurisdiction
from civic_hub.meetings import Meeting


def _setup():
    api.REGISTRY._by_fips.clear()
    api.MEETINGS.clear()
    for i in range(1, 8):
        api.REGISTRY.add(Jurisdiction(fips=f"0100{i}", name=f"County {i}", state="AL"))
        api.MEETINGS.append(Meeting(fips="01001", title=f"Meeting {i}", date=dt.date(2026, 1, i)))


def test_paginate_slices_and_counts():
    response = Response()
    assert paginate(list(range(10)), 3, 4, response) == [4, 5, 6]
    assert response.headers["X-Total-Count"] == "10"


def test_jurisdictions_are_paged():
    _setup()
    r = TestClient(api.app).get("/jurisdictions", params={"limit": 2, "offset": 1})
    assert r.status_code == 200
    assert [j["fips"] for j in r.json()] == ["01002", "01003"]
    assert r.headers["x-total-count"] == "7"


def test_meetings_are_paged_oldest_first():
    _setup()
    r = TestClient(api.app).get("/jurisdictions/01001/meetings", params={"limit": 3})
    assert [m["title"] for m in r.json()] == ["Meeting 1", "Meeting 2", "Meeting 3"]
    assert r.headers["x-total-count"] == "7"


def test_default_page_holds_everything_under_fifty():
    _setup()
    assert len(TestClient(api.app).get("/jurisdictions").json()) == 7
'''),
    dict(
        slug="csv_export",
        source="feat(export): CSV download of meetings",
        statement="Add a CSV export of meetings: export.to_csv(meetings) with columns fips, date, title, "
                  "agenda_item_count (oldest first), served at GET /meetings.csv.",
        new_names=["to_csv"],
        max_added_lines=40,
        bugs=[
            (_EXPORT, "import csv\nimport io\nimport json\n", "import json\n"),
            (_EXPORT, r'''CSV_COLUMNS = ["fips", "date", "title", "agenda_item_count"]


def to_csv(meetings: list[Meeting]) -> str:
    """One row per meeting, oldest first (then by FIPS), after a header row of CSV_COLUMNS."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for m in sorted(meetings, key=lambda m: (m.date, m.fips)):
        writer.writerow([m.fips, m.date.isoformat(), m.title, len(m.agenda)])
    return out.getvalue()


''', ""),
            (_API, "from fastapi.responses import PlainTextResponse\n\nfrom .export import to_csv\n", "\n"),
            (_API, '''

@app.get("/meetings.csv", response_class=PlainTextResponse)
def meetings_csv():
    return PlainTextResponse(to_csv(MEETINGS), media_type="text/csv")
''', ""),
        ],
        test="test_csv_export.py",
        test_code='''import datetime as dt

from fastapi.testclient import TestClient

from civic_hub import api
from civic_hub.export import to_csv
from civic_hub.meetings import AgendaItem, Meeting

MEETINGS = [
    Meeting(fips="01003", title="Budget, second reading", date=dt.date(2026, 3, 2),
            agenda=[AgendaItem(number="1", title="Call to order")]),
    Meeting(fips="01001", title="Regular", date=dt.date(2026, 2, 1)),
]


def test_to_csv_header_and_order():
    lines = to_csv(MEETINGS).splitlines()
    assert lines[0] == "fips,date,title,agenda_item_count"
    assert lines[1] == "01001,2026-02-01,Regular,0"
    assert lines[2] == '01003,2026-03-02,"Budget, second reading",1'


def test_csv_endpoint():
    api.MEETINGS.clear()
    api.MEETINGS.extend(MEETINGS)
    r = TestClient(api.app).get("/meetings.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.text.splitlines()[0] == "fips,date,title,agenda_item_count"
'''),
    dict(
        slug="parse_agenda",
        source="feat(llm): split agenda text into numbered items",
        statement="Agendas arrive as plain text. Add parse_agenda(text) in civic_hub/meetings.py that turns numbered "
                  "lines like '1. Call to order' or '3) Public comment' into AgendaItem(number, title); a lettered "
                  "line such as '2a. Minutes of May 5' becomes a child of item 2. Ignore lines that are not numbered.",
        new_names=["parse_agenda"],
        max_added_lines=40,
        bugs=[
            (_MEET, "import datetime as dt\nimport re\n", "import datetime as dt\n"),
            (_MEET, r'''

_ITEM = re.compile(r"^\s*(\d+)([a-z])?[.)]\s+(.+?)\s*$")


def parse_agenda(text: str) -> list[AgendaItem]:
    """Numbered agenda lines ('1. Call to order', '2a. Minutes of May 5') as items. A lettered line is a child of the
    numbered item just above it with the same number; lines that are not numbered are ignored."""
    items: list[AgendaItem] = []
    for line in text.splitlines():
        m = _ITEM.match(line)
        if not m:
            continue
        number, letter, title = m.groups()
        if letter and items and items[-1].number == number:
            items[-1].children.append(AgendaItem(number=number + letter, title=title))
        else:
            items.append(AgendaItem(number=number, title=title))
    return items
''', ""),
        ],
        test="test_parse_agenda.py",
        test_code='''from civic_hub.meetings import parse_agenda

TEXT = """CITY COUNCIL - REGULAR MEETING
1. Call to order
2. Consent agenda
2a. Minutes of May 5
2b. Payroll
3) Public comment
Adjourn when finished
"""


def test_numbered_lines_become_items():
    items = parse_agenda(TEXT)
    assert [(i.number, i.title) for i in items] == [("1", "Call to order"), ("2", "Consent agenda"),
                                                     ("3", "Public comment")]


def test_lettered_lines_are_children():
    items = parse_agenda(TEXT)
    assert [(c.number, c.title) for c in items[1].children] == [("2a", "Minutes of May 5"), ("2b", "Payroll")]


def test_text_without_numbered_lines():
    assert parse_agenda("Agenda to follow") == []
'''),
    dict(
        slug="follow_next_pages",
        source="fix(ingestion): fetch every page of a meeting listing",
        statement="Sync only gets the first page of meetings; the listing API pages its results with a \"next\" link.",
        bugs=[
            (_SYNC, '''    items: list[dict] = []
    for _ in range(max_pages):
        response = client.get(url)
        response.raise_for_status()
        page = response.json()
        items.extend(page.get("items", []))
        url = page.get("next")
        if not url:
            break
    return items
''', '''    response = client.get(url)
    response.raise_for_status()
    return response.json().get("items", [])
'''),
        ],
        test="test_follow_next_pages.py",
        test_code='''import httpx

from civic_hub.sync import fetch_all_meetings, sync_jurisdiction

BASE = "https://city.example/meetings?fips=01001"
PAGES = {
    BASE: {"items": [{"title": "A", "date": "2026-01-05"}], "next": BASE + "&page=2"},
    BASE + "&page=2": {"items": [{"title": "B", "date": "2026-01-12"}], "next": BASE + "&page=3"},
    BASE + "&page=3": {"items": [{"title": "C", "date": "2026-01-19"}], "next": None},
}


def _client():
    return httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=PAGES[str(req.url)])))


def test_follows_next_links():
    assert [i["title"] for i in fetch_all_meetings(_client(), BASE)] == ["A", "B", "C"]


def test_stops_at_max_pages():
    assert len(fetch_all_meetings(_client(), BASE, max_pages=2)) == 2


def test_sync_gets_every_meeting():
    assert [m.title for m in sync_jurisdiction(_client(), "01001", "https://city.example")] == ["A", "B", "C"]
'''),
    dict(
        slug="retry_after_429",
        source="fix(core-lib): honour Retry-After when a server rate-limits downloads",
        statement="download_document fails on the first HTTP 429. Wait as the Retry-After header says and try again, "
                  "up to attempts tries in all, then raise RateLimited. Read the header with a new "
                  "retry_after_seconds(response, default=1.0, cap=60.0): seconds as a number, the default when it is "
                  "missing or not a number, never above the cap.",
        new_names=["retry_after_seconds", "RateLimited"],
        max_added_lines=40,
        bugs=[
            (_DOCS, '''class RateLimited(Exception):
    """Still rate-limited after every attempt."""


def retry_after_seconds(response: requests.Response, default: float = 1.0, cap: float = 60.0) -> float:
    """Seconds to wait, from a Retry-After header given in seconds: the default when it is missing or not a number,
    never below 0 and never above cap."""
    try:
        seconds = float(response.headers.get("Retry-After"))
    except (TypeError, ValueError):
        return default
    return max(0.0, min(seconds, cap))


''', ""),
            (_DOCS, '''    """The document's bytes. On 429, wait as Retry-After says and try again, up to attempts in all, then raise
    RateLimited. Any other error status raises at once."""
    for attempt in range(attempts):
        response = session.get(url, timeout=30)
        if response.status_code != 429:
            response.raise_for_status()
            return response.content
        if attempt < attempts - 1:
            sleep(retry_after_seconds(response))
    raise RateLimited(f"{url}: still rate-limited after {attempts} attempts")
''', '''    """The document's bytes."""
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return response.content
'''),
        ],
        test="test_retry_after_429.py",
        test_code='''import pytest
import requests
from requests.adapters import BaseAdapter

from civic_hub.documents import RateLimited, download_document, retry_after_seconds


class Script(BaseAdapter):
    """Answers each request with the next scripted (status, headers, body); repeats the last one."""

    def __init__(self, replies):
        super().__init__()
        self.replies = list(replies)
        self.calls = 0

    def send(self, request, **kwargs):
        status, headers, body = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        r = requests.Response()
        r.status_code = status
        r.headers.update(headers)
        r._content = body
        r.url = request.url
        r.request = request
        return r

    def close(self):
        pass


def _session(replies):
    s = requests.Session()
    adapter = Script(replies)
    s.mount("https://", adapter)
    return s, adapter


def _response(headers):
    r = requests.Response()
    r.headers.update(headers)
    return r


def test_retry_after_reads_seconds_with_default_and_cap():
    assert retry_after_seconds(_response({"Retry-After": "7"})) == 7.0
    assert retry_after_seconds(_response({})) == 1.0
    assert retry_after_seconds(_response({"Retry-After": "soon"})) == 1.0
    assert retry_after_seconds(_response({"Retry-After": "600"})) == 60.0


def test_waits_and_retries_after_429():
    s, adapter = _session([(429, {"Retry-After": "2"}, b""), (200, {}, b"%PDF")])
    waits = []
    assert download_document(s, "https://city.example/a.pdf", sleep=waits.append) == b"%PDF"
    assert waits == [2.0] and adapter.calls == 2


def test_gives_up_with_rate_limited():
    s, adapter = _session([(429, {"Retry-After": "1"}, b"")])
    with pytest.raises(RateLimited):
        download_document(s, "https://city.example/a.pdf", attempts=3, sleep=lambda _: None)
    assert adapter.calls == 3


def test_other_errors_raise_at_once():
    s, adapter = _session([(404, {}, b"")])
    with pytest.raises(requests.HTTPError):
        download_document(s, "https://city.example/a.pdf", sleep=lambda _: None)
    assert adapter.calls == 1
'''),
    dict(
        slug="ttl_cache",
        source="feat(core-lib): cache fetched pages for a while",
        statement="Add a time-limited cache for fetched pages in civic_hub/cache.py: TTLCache(ttl_seconds, "
                  "clock=time.monotonic) with get(key, default=None), set(key, value) and len() counting only live "
                  "entries (an entry expires ttl_seconds after it is set), and cached_get(client, url, cache) that "
                  "fetches only when there is no live copy.",
        new_names=["TTLCache", "cached_get"],
        max_added_lines=60,
        bugs=[
            (_CACHE, '''import time


class TTLCache:
    """Values expire ttl_seconds after they are set. clock is injectable so tests need not sleep."""

    def __init__(self, ttl_seconds: float, clock=time.monotonic):
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._data: dict = {}

    def get(self, key, default=None):
        hit = self._data.get(key)
        if hit is None:
            return default
        value, expires = hit
        if self._clock() >= expires:
            del self._data[key]
            return default
        return value

    def set(self, key, value) -> None:
        self._data[key] = (value, self._clock() + self.ttl_seconds)

    def __len__(self) -> int:
        now = self._clock()
        return sum(1 for _, expires in self._data.values() if expires > now)


def cached_get(client, url: str, cache: TTLCache) -> str:
    """The page's text, fetched with client only when the cache has no live copy."""
    text = cache.get(url)
    if text is None:
        response = client.get(url)
        response.raise_for_status()
        text = response.text
        cache.set(url, text)
    return text
''', ""),
        ],
        test="test_ttl_cache.py",
        test_code='''import httpx

from civic_hub.cache import TTLCache, cached_get


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def test_entries_expire():
    clock = Clock()
    cache = TTLCache(10, clock=clock)
    cache.set("a", 1)
    assert cache.get("a") == 1 and len(cache) == 1
    clock.t += 10
    assert cache.get("a") is None and cache.get("a", "x") == "x" and len(cache) == 0


def test_cached_get_fetches_once_until_expiry():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, text="page")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    clock = Clock()
    cache = TTLCache(60, clock=clock)
    assert cached_get(client, "https://city.example/x", cache) == "page"
    assert cached_get(client, "https://city.example/x", cache) == "page"
    assert len(calls) == 1
    clock.t += 61
    cached_get(client, "https://city.example/x", cache)
    assert len(calls) == 2
'''),
    dict(
        slug="name_search",
        source="feat(api): search jurisdictions by name",
        statement="Add GET /jurisdictions/search?q= matching names regardless of case, accents or words like 'County' "
                  "(normalize_name in jurisdictions.py), sorted by name.",
        new_names=["normalize_name"],
        max_added_lines=40,
        bugs=[
            (_JUR, "import unicodedata\n\nfrom pydantic", "from pydantic"),
            (_JUR, '''def normalize_name(name: str) -> str:
    """How names are compared: accents removed, lower case, the words 'city of', 'county' and 'parish' dropped,
    single spaces."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    for word in ("city of ", " county", " parish"):
        text = text.replace(word, " ")
    return " ".join(text.split())


''', ""),
            (_JUR, '''

    def search(self, query: str) -> list[Jurisdiction]:
        """Jurisdictions whose normalized name contains the normalized query, by normalized name."""
        q = normalize_name(query)
        found = [j for j in self._by_fips.values() if q in normalize_name(j.name)]
        return sorted(found, key=lambda j: normalize_name(j.name))
''', "\n"),
            (_API, '''@app.get("/jurisdictions/search")
def search_jurisdictions(q: str = Query(..., min_length=1)):
    return REGISTRY.search(q)


''', ""),
        ],
        test="test_name_search.py",
        test_code='''from fastapi.testclient import TestClient

from civic_hub import api
from civic_hub.jurisdictions import Jurisdiction, normalize_name


def _setup():
    api.REGISTRY._by_fips.clear()
    for fips, name in [("22071", "Orleans Parish"), ("35001", "Bernalillo County"), ("35049", "Santa Fe County"),
                       ("06075", "City of San Francisco"), ("72127", "San Juan")]:
        api.REGISTRY.add(Jurisdiction(fips=fips, name=name, state="XX"))


def test_normalize_name():
    assert normalize_name("Do\\u00f1a Ana County") == "dona ana"
    assert normalize_name("City of  San Francisco") == "san francisco"
    assert normalize_name("ORLEANS PARISH") == "orleans"


def test_search_ignores_case_accents_and_county():
    _setup()
    r = TestClient(api.app).get("/jurisdictions/search", params={"q": "SAN"})
    assert r.status_code == 200
    assert [j["name"] for j in r.json()] == ["City of San Francisco", "San Juan", "Santa Fe County"]


def test_lookup_by_fips_still_works():
    _setup()
    assert TestClient(api.app).get("/jurisdictions/35001").json()["name"] == "Bernalillo County"
'''),
    dict(
        slug="meetings_table",
        source="feat(cli): a console table of meetings",
        statement="Add a console view of meetings to civic_hub/export.py: meetings_table(meetings) returns a rich "
                  "Table titled 'Meetings' with columns Date, FIPS, Title and Items (the number of agenda items), "
                  "oldest first, ending with a totals row in its own section; render_meetings(meetings) returns it "
                  "as plain text 100 columns wide.",
        new_names=["meetings_table", "render_meetings"],
        max_added_lines=40,
        bugs=[
            (_EXPORT, "from rich.console import Console\nfrom rich.table import Table\n\n", ""),
            (_EXPORT, '''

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
''', ""),
        ],
        test="test_meetings_table.py",
        test_code='''import datetime as dt

from civic_hub.export import meetings_table, render_meetings
from civic_hub.meetings import AgendaItem, Meeting

MEETINGS = [
    Meeting(fips="01003", title="Budget hearing", date=dt.date(2026, 3, 2),
            agenda=[AgendaItem(number="1", title="a"), AgendaItem(number="2", title="b")]),
    Meeting(fips="01001", title="Regular session", date=dt.date(2026, 2, 1),
            agenda=[AgendaItem(number="1", title="a")]),
]


def test_table_title_columns_and_rows():
    table = meetings_table(MEETINGS)
    assert table.title == "Meetings"
    assert [c.header for c in table.columns] == ["Date", "FIPS", "Title", "Items"]
    assert table.row_count == 3


def test_rendered_text_is_oldest_first_with_totals():
    text = render_meetings(MEETINGS)
    assert text.index("Regular session") < text.index("Budget hearing")
    assert "2 meetings" in text
    total_line = next(line for line in text.splitlines() if "Total" in line)
    assert "3" in total_line
'''),
    dict(
        slug="numeric_fips",
        source="fix(ingestion): keep the leading zero of FIPS codes",
        statement="Alabama counties are not found when a FIPS code comes in as a number (1001 instead of 01001).",
        bugs=[
            (_JUR, "        return str(value).strip().zfill(5)\n", "        return str(value).strip()\n"),
            (_JUR, "        return self._by_fips.get(str(fips).strip().zfill(5))\n",
             "        return self._by_fips.get(str(fips))\n"),
        ],
        test="test_numeric_fips.py",
        test_code='''from civic_hub.jurisdictions import Jurisdiction, Registry


def test_numeric_fips_is_padded():
    assert Jurisdiction(fips=1001, name="Autauga County", state="AL").fips == "01001"


def test_lookup_by_number_or_text():
    registry = Registry([Jurisdiction(fips="01001", name="Autauga County", state="AL")])
    assert registry.get(1001).name == "Autauga County"
    assert registry.get("01001").name == "Autauga County"
    assert registry.get(" 1001 ").name == "Autauga County"
'''),
    dict(
        slug="user_agent",
        source="fix(core-lib): send our User-Agent on every request",
        statement="Some city sites answer 403 to our sync: requests go out with httpx's default User-Agent instead of "
                  "ours (USER_AGENT).",
        bugs=[
            (_SYNC, '''    headers = {"User-Agent": USER_AGENT, **kwargs.pop("headers", {})}
    return httpx.Client(headers=headers, timeout=10.0, **kwargs)
''', '''    return httpx.Client(timeout=10.0, **kwargs)
'''),
        ],
        test="test_user_agent.py",
        test_code='''import httpx

from civic_hub.sync import USER_AGENT, make_client


def test_client_sends_our_user_agent():
    seen = {}

    def handler(request):
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(200, json={"items": [], "next": None})

    with make_client(transport=httpx.MockTransport(handler)) as client:
        client.get("https://city.example/meetings")
    assert seen["ua"] == USER_AGENT


def test_extra_headers_are_kept():
    seen = {}

    def handler(request):
        seen.update(request.headers)
        return httpx.Response(200)

    with make_client(transport=httpx.MockTransport(handler), headers={"X-Key": "k"}) as client:
        client.get("https://city.example/")
    assert seen["x-key"] == "k" and seen["user-agent"] == USER_AGENT
'''),
    dict(
        slug="website_scheme",
        source="fix(ingestion): store official websites with a scheme",
        statement="Jurisdictions whose website is given as 'www.example.gov' get broken links; store it with https:// "
                  "in front.",
        bugs=[
            (_JUR, '''

    @field_validator("website")
    @classmethod
    def _with_scheme(cls, value):
        if value and not value.startswith(("http://", "https://")):
            return "https://" + value
        return value
''', ""),
        ],
        test="test_website_scheme.py",
        test_code='''from civic_hub.jurisdictions import Jurisdiction


def test_bare_host_gets_https():
    j = Jurisdiction(fips="01001", name="Autauga County", state="AL", website="www.autaugaco.gov")
    assert j.website == "https://www.autaugaco.gov"


def test_existing_scheme_and_none_are_kept():
    assert Jurisdiction(fips="01001", name="A", state="AL", website="http://old.example.gov").website == \\
        "http://old.example.gov"
    assert Jurisdiction(fips="01001", name="A", state="AL").website is None
'''),
    dict(
        slug="json_dates",
        source="fix(export): JSON export of dates",
        statement="JSON export of meetings crashes: Object of type date is not JSON serializable.",
        bugs=[
            (_EXPORT, 'json.dumps([m.model_dump(mode="json") for m in meetings])',
             "json.dumps([m.model_dump() for m in meetings])"),
        ],
        test="test_json_dates.py",
        test_code='''import datetime as dt
import json

from civic_hub.export import to_json
from civic_hub.meetings import AgendaItem, Meeting


def test_json_export_has_iso_dates():
    meeting = Meeting(fips="01001", title="Regular", date=dt.date(2026, 2, 1),
                      agenda=[AgendaItem(number="1", title="Call to order")])
    data = json.loads(to_json([meeting]))
    assert data[0]["date"] == "2026-02-01"
    assert data[0]["agenda"][0]["title"] == "Call to order"
'''),
]
