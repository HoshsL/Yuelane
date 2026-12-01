"""Request and response models for the TideFade API."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer

from app.core.time import iso_utc


class MasteryEventCreate(BaseModel):
    """One learning event for a specific word sense."""

    word_sense_id: int = Field(ge=1)
    event_type: str = Field(min_length=1, max_length=40)
    value: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    article_id: UUID | None = None


class MasteryEventOut(BaseModel):
    """The state after the event, with the reason for any level change."""

    word_sense_id: int
    mastery: float
    level: int
    level_label: str
    state: str
    changed: bool
    reason: str


class MasteryOut(BaseModel):
    """The current state of one word sense for this user."""

    word_sense_id: int
    mastery: float
    level: int
    level_label: str
    state: str
    consecutive_up: int
    last_change_at: datetime | None

    @field_serializer("last_change_at")
    def _serialise_datetime(self, value: datetime | None) -> str | None:
        return iso_utc(value)
