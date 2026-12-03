"""Meetings and their agendas."""
import datetime as dt
import re

from pydantic import BaseModel, Field


class AgendaItem(BaseModel):
    number: str
    title: str
    children: list["AgendaItem"] = Field(default_factory=list)


class Meeting(BaseModel):
    fips: str
    title: str
    date: dt.date
    agenda: list[AgendaItem] = Field(default_factory=list)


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
