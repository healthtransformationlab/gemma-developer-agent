"""Dates found in meeting titles."""
import datetime as dt
import re

_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
     "december"], start=1)}

_ISO = re.compile(r"\b(\d{4})[-./](\d{1,2})[-./](\d{1,2})\b")
_US = re.compile(r"\b(\d{1,2})[-./](\d{1,2})[-./](\d{2}|\d{4})\b")
_LONG = re.compile(r"\b(" + "|".join(_MONTHS) + r")\s+(\d{1,2}),?\s+(\d{4})\b", re.IGNORECASE)


def _year(text: str) -> int:
    year = int(text)
    return year + 2000 if year < 100 else year


def meeting_date_from_title(title: str) -> dt.date | None:
    """The date a meeting title names, or None. Handles 2026-04-14, 2026.04.14, 04/14/2026, 04.28.26 and
    "April 14, 2026"."""
    if m := _ISO.search(title):
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if m := _US.search(title):
        return dt.date(_year(m.group(3)), int(m.group(1)), int(m.group(2)))
    if m := _LONG.search(title):
        return dt.date(int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2)))
    return None
