"""Choosing which scraped URLs are a person's profile page."""
import re

_NOT_A_PERSON = re.compile(r"/(departments?|agendas?|minutes|calendar|news|search)(/|$)", re.IGNORECASE)


def is_person_profile(url: str) -> bool:
    """True for a URL that looks like one person's page, not a listing or a department page."""
    path = re.sub(r"^https?://[^/]+", "", url)
    return bool(path.strip("/")) and not _NOT_A_PERSON.search(path)
