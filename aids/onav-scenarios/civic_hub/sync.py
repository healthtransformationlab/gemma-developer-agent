"""Pulling meeting lists from a jurisdiction's listing API with httpx; the API pages its results."""
import httpx

from .meetings import Meeting

USER_AGENT = "civic-hub/0.1 (+https://example.invalid/bot)"


def make_client(**kwargs) -> httpx.Client:
    """The client every sync uses. It identifies itself: some city sites refuse requests without a User-Agent."""
    headers = {"User-Agent": USER_AGENT, **kwargs.pop("headers", {})}
    return httpx.Client(headers=headers, timeout=10.0, **kwargs)


def fetch_all_meetings(client: httpx.Client, url: str, max_pages: int = 50) -> list[dict]:
    """Every item of a paged listing. Each page is {"items": [...], "next": url or null}; follow "next" until it is
    null, at most max_pages pages."""
    items: list[dict] = []
    for _ in range(max_pages):
        response = client.get(url)
        response.raise_for_status()
        page = response.json()
        items.extend(page.get("items", []))
        url = page.get("next")
        if not url:
            break
    return items


def sync_jurisdiction(client: httpx.Client, fips: str, base_url: str) -> list[Meeting]:
    raw = fetch_all_meetings(client, f"{base_url}/meetings?fips={fips}")
    return [Meeting(fips=fips, title=r["title"], date=r["date"]) for r in raw]
