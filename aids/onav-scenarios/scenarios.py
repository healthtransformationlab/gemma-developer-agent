"""The scenarios: each is a bug put into the correct app, an issue written like open-navigator's commit messages, and a
test that must fail with the bug and pass with the fix. "source" names the kind of open-navigator commit it imitates.
Aid only (README.md): never a finding, never evidence for one."""

SCENARIOS = [
    dict(
        slug="iso_dot_dates",
        source="fix(llm): parse dot-separated ISO dates in meeting titles",
        statement="Meeting titles with dot-separated ISO dates like 'Council Meeting 2026.04.14' come back with no "
                  "date. They should parse like 2026-04-14 does.",
        bug=("civic_app/dates.py", r'_ISO = re.compile(r"\b(\d{4})[-./](\d{1,2})[-./](\d{1,2})\b")',
             r'_ISO = re.compile(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b")'),
        test="test_iso_dot_dates.py",
        test_code='''import datetime as dt

from civic_app.dates import meeting_date_from_title


def test_dot_separated_iso_date():
    assert meeting_date_from_title("Council Meeting 2026.04.14") == dt.date(2026, 4, 14)


def test_dashed_iso_date_still_parses():
    assert meeting_date_from_title("Budget Hearing 2026-04-14") == dt.date(2026, 4, 14)
'''),
    dict(
        slug="two_digit_years",
        source="fix(llm): parse dot-separated dates (04.28.26) in meeting titles",
        statement="Titles like 'Work Session 04.28.26' parse to year 26 instead of 2026.",
        bug=("civic_app/dates.py", "    return year + 2000 if year < 100 else year", "    return year"),
        test="test_two_digit_years.py",
        test_code='''import datetime as dt

from civic_app.dates import meeting_date_from_title


def test_two_digit_year_is_this_century():
    assert meeting_date_from_title("Work Session 04.28.26") == dt.date(2026, 4, 28)


def test_four_digit_year_unchanged():
    assert meeting_date_from_title("Work Session 04/28/2026") == dt.date(2026, 4, 28)
'''),
    dict(
        slug="retry_dropped_connections",
        source="fix(llm): survive network drops without killing the batch",
        statement="fetch_text gives up on the first dropped connection; a ConnectError or ReadTimeout should be "
                  "retried like a 503.",
        bug=("civic_app/http_client.py",
             "        except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError) as e:\n            last = e\n",
             "        except httpx.RemoteProtocolError as e:\n            last = e\n"),
        test="test_retry_dropped_connections.py",
        test_code='''import httpx

from civic_app.http_client import fetch_text


def _client(failures):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] <= len(failures):
            raise failures[calls["n"] - 1]
        return httpx.Response(200, text="agenda")
    return httpx.Client(transport=httpx.MockTransport(handler)), calls


def test_connect_error_is_retried():
    client, calls = _client([httpx.ConnectError("dropped")])
    assert fetch_text(client, "https://council.example/agenda", retries=2) == "agenda"
    assert calls["n"] == 2


def test_read_timeout_is_retried():
    client, _ = _client([httpx.ReadTimeout("slow"), httpx.ReadTimeout("slow")])
    assert fetch_text(client, "https://council.example/agenda", retries=3) == "agenda"
'''),
    dict(
        slug="give_up_raises",
        source="feat(civicsearch): enhance error handling in HTTP retries",
        statement="When every retry fails, fetch_text returns an empty string instead of raising FetchError, so "
                  "callers store blank pages.",
        bug=("civic_app/http_client.py",
             '    raise FetchError(f"{url}: gave up after {retries + 1} attempts") from last\n',
             '    return ""\n'),
        test="test_give_up_raises.py",
        test_code='''import httpx
import pytest

from civic_app.http_client import FetchError, fetch_text


def test_raises_after_every_retry_fails():
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(503)))
    with pytest.raises(FetchError):
        fetch_text(client, "https://council.example/minutes", retries=2)
'''),
    dict(
        slug="fiscal_year_text",
        source="feat: change fiscal_year type to VARCHAR(4) in finance ingestion",
        statement="fiscal_year should be stored as a 4-character string; an int year from the feed is rejected.",
        bug=("civic_app/models.py",
             '    @field_validator("fiscal_year", mode="before")\n    @classmethod\n    def _year_as_text(cls, value):\n        return str(value).strip()\n',
             ""),
        test="test_fiscal_year_text.py",
        test_code='''from civic_app.models import FinanceRecord


def test_int_year_becomes_text():
    record = FinanceRecord(jurisdiction_id="13031", fiscal_year=2025, amount_usd=10.0)
    assert record.fiscal_year == "2025"


def test_year_with_spaces_is_trimmed():
    assert FinanceRecord(jurisdiction_id="13031", fiscal_year=" 2025 ", amount_usd=1.0).fiscal_year == "2025"
'''),
    dict(
        slug="shared_skip_list",
        source="test(core-lib): pipeline schemas",
        statement="Adding a source to one PipelineSettings' skip_sources adds it to every other PipelineSettings.",
        bug=("civic_app/pipeline.py",
             "from dataclasses import dataclass, field\n",
             "from dataclasses import dataclass, field  # noqa: F401\n\n_SKIP: list[str] = []\n"),
        bug2=("civic_app/pipeline.py",
              "    skip_sources: list[str] = field(default_factory=list)\n",
              "    skip_sources: list[str] = field(default_factory=lambda: _SKIP)\n"),
        test="test_shared_skip_list.py",
        test_code='''from civic_app.pipeline import PipelineSettings


def test_skip_lists_are_independent():
    a, b = PipelineSettings(), PipelineSettings()
    a.skip_sources.append("youtube")
    assert b.skip_sources == []
'''),
    dict(
        slug="no_date_is_422",
        source="fix(api): return a client error for titles without a date",
        statement="GET /meetings/date returns 500 for a title with no date in it; it should be a 422.",
        bug=("civic_app/api.py",
             '    if date is None:\n        raise HTTPException(status_code=422, detail="no date in title")\n    return {"date": date.isoformat()}\n',
             '    return {"date": date.isoformat()}\n'),
        test="test_no_date_is_422.py",
        test_code='''from fastapi.testclient import TestClient

from civic_app.api import app

client = TestClient(app, raise_server_exceptions=False)


def test_title_without_date_is_422():
    assert client.get("/meetings/date", params={"title": "Special Session"}).status_code == 422


def test_title_with_date_still_works():
    r = client.get("/meetings/date", params={"title": "Council 2026-04-14"})
    assert r.status_code == 200 and r.json() == {"date": "2026-04-14"}
'''),
    dict(
        slug="missing_amount_dash",
        source="fix(report): budgets with missing amounts crash the console report",
        statement="render() crashes when a row's amount_usd is None; show a dash instead.",
        bug=("civic_app/report.py", '"-" if amount is None else f"{amount:,.0f}"', 'f"{amount:,.0f}"'),
        test="test_missing_amount_dash.py",
        test_code='''from civic_app.report import render


def test_missing_amount_shows_a_dash():
    text = render([{"jurisdiction_id": "13031", "fiscal_year": "2025", "amount_usd": None}])
    assert "13031" in text and " - " in text


def test_amount_is_formatted():
    assert "1,250,000" in render([{"jurisdiction_id": "x", "fiscal_year": "2025", "amount_usd": 1250000.0}])
'''),
    dict(
        slug="download_timeout",
        source="fix(ingestion): downloads hang forever on a stalled server",
        statement="download_csv can hang forever: it does not pass a timeout to session.get.",
        bug=("civic_app/downloads.py", "    response = session.get(url, timeout=timeout)\n",
             "    response = session.get(url)\n"),
        test="test_download_timeout.py",
        test_code='''from unittest import mock

from civic_app.downloads import DEFAULT_TIMEOUT, download_csv


def test_timeout_is_passed():
    session = mock.Mock()
    session.get.return_value.content = b"a,b\\n1,2\\n"
    assert download_csv(session, "https://data.example/x.csv") == [["a", "b"], ["1", "2"]]
    assert session.get.call_args.kwargs.get("timeout") == DEFAULT_TIMEOUT
'''),
    dict(
        slug="department_not_person",
        source="Add regex check for non-person profile URLs",
        statement="Department and agenda pages are being saved as people's profiles, e.g. /departments/clerk.",
        bug=("civic_app/contacts.py",
             '    return bool(path.strip("/")) and not _NOT_A_PERSON.search(path)\n',
             '    return bool(path.strip("/"))\n'),
        test="test_department_not_person.py",
        test_code='''from civic_app.contacts import is_person_profile


def test_department_page_is_not_a_person():
    assert not is_person_profile("https://county.example/departments/clerk")
    assert not is_person_profile("https://county.example/agendas/2026")


def test_person_page_is_a_person():
    assert is_person_profile("https://county.example/commissioners/jane-doe")
'''),
]
