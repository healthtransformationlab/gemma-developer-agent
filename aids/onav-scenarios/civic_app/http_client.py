"""Fetching pages from council websites, which drop connections often."""
import time

import httpx

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class FetchError(Exception):
    """A page could not be fetched after every retry."""


def fetch_text(client: httpx.Client, url: str, retries: int = 3, backoff: float = 0.0) -> str:
    """The page's text. Retries on a retryable status and on a dropped or timed-out connection, then raises
    FetchError."""
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = client.get(url)
        except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError) as e:
            last = e
        else:
            if response.status_code not in RETRYABLE_STATUS:
                response.raise_for_status()
                return response.text
            last = FetchError(f"{url}: HTTP {response.status_code}")
        if attempt < retries:
            time.sleep(backoff * (2 ** attempt))
    raise FetchError(f"{url}: gave up after {retries + 1} attempts") from last
