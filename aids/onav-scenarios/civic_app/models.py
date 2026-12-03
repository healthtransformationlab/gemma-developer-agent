"""Records the service stores."""
from pydantic import BaseModel, Field, field_validator


class FinanceRecord(BaseModel):
    """One government finance line. fiscal_year is a four-character string, as the source publishes it."""
    jurisdiction_id: str
    fiscal_year: str = Field(min_length=4, max_length=4)
    amount_usd: float

    @field_validator("fiscal_year", mode="before")
    @classmethod
    def _year_as_text(cls, value):
        return str(value).strip()


class Contact(BaseModel):
    """A person's public contact page."""
    name: str
    profile_url: str
    tags: list[str] = Field(default_factory=list)
