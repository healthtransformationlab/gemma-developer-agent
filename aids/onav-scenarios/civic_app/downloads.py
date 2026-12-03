"""Downloading published CSV files with requests."""
import requests

DEFAULT_TIMEOUT = 30


def download_csv(session: requests.Session, url: str, timeout: float = DEFAULT_TIMEOUT) -> list[list[str]]:
    """The CSV's rows, header included, as lists of strings."""
    response = session.get(url, timeout=timeout)
    response.raise_for_status()
    text = response.content.decode("utf-8-sig")
    return [line.split(",") for line in text.splitlines() if line.strip()]
