"""Downloading agenda documents with requests. Servers rate-limit with HTTP 429 and a Retry-After header."""
import time

import requests


class RateLimited(Exception):
    """Still rate-limited after every attempt."""


def retry_after_seconds(response: requests.Response, default: float = 1.0, cap: float = 60.0) -> float:
    """Seconds to wait, from a Retry-After header given in seconds: the default when it is missing or not a number,
    never below 0 and never above cap."""
    try:
        seconds = float(response.headers.get("Retry-After"))
    except (TypeError, ValueError):
        return default
    return max(0.0, min(seconds, cap))


def download_document(session: requests.Session, url: str, attempts: int = 3, sleep=time.sleep) -> bytes:
    """The document's bytes. On 429, wait as Retry-After says and try again, up to attempts in all, then raise
    RateLimited. Any other error status raises at once."""
    for attempt in range(attempts):
        response = session.get(url, timeout=30)
        if response.status_code != 429:
            response.raise_for_status()
            return response.content
        if attempt < attempts - 1:
            sleep(retry_after_seconds(response))
    raise RateLimited(f"{url}: still rate-limited after {attempts} attempts")
