"""Jurisdictions (counties, cities, parishes), keyed by their five-digit FIPS code."""
import unicodedata

from pydantic import BaseModel, field_validator


class Jurisdiction(BaseModel):
    """One government. fips is always five digits; website always has a scheme."""
    fips: str
    name: str
    state: str
    website: str | None = None

    @field_validator("fips", mode="before")
    @classmethod
    def _five_digits(cls, value):
        return str(value).strip().zfill(5)

    @field_validator("website")
    @classmethod
    def _with_scheme(cls, value):
        if value and not value.startswith(("http://", "https://")):
            return "https://" + value
        return value


def normalize_name(name: str) -> str:
    """How names are compared: accents removed, lower case, the words 'city of', 'county' and 'parish' dropped,
    single spaces."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    for word in ("city of ", " county", " parish"):
        text = text.replace(word, " ")
    return " ".join(text.split())


class Registry:
    """The jurisdictions the hub knows, by FIPS code."""

    def __init__(self, items=()):
        self._by_fips: dict[str, Jurisdiction] = {}
        for item in items:
            self.add(item)

    def add(self, jurisdiction: Jurisdiction) -> None:
        self._by_fips[jurisdiction.fips] = jurisdiction

    def get(self, fips) -> Jurisdiction | None:
        return self._by_fips.get(str(fips).strip().zfill(5))

    def all(self) -> list[Jurisdiction]:
        return sorted(self._by_fips.values(), key=lambda j: j.fips)

    def search(self, query: str) -> list[Jurisdiction]:
        """Jurisdictions whose normalized name contains the normalized query, by normalized name."""
        q = normalize_name(query)
        found = [j for j in self._by_fips.values() if q in normalize_name(j.name)]
        return sorted(found, key=lambda j: normalize_name(j.name))
