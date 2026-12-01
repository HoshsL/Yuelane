"""Request and response models for the TideFade API."""

from datetime import datetime

from pydantic import BaseModel, Field, field_serializer

from app.core.time import iso_utc
from app.providers.dictionary import SenseRecord


class MasteryEventCreate(BaseModel):
    """One learning event for a specific word sense."""

    word_sense_id: int = Field(ge=1)
    event_type: str = Field(min_length=1, max_length=40)
    value: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    article_id: int | None = None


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


class SenseSeedOut(BaseModel):
    """A dictionary entry as offered by the local provider."""

    sense_key: str
    lemma: str
    pos: str | None
    definition_zh: str
    definition_en: str | None
    cues: list[str]

    @classmethod
    def from_record(cls, record: SenseRecord) -> "SenseSeedOut":
        return cls(
            sense_key=record.sense_key,
            lemma=record.lemma,
            pos=record.pos,
            definition_zh=record.definition_zh,
            definition_en=record.definition_en,
            cues=list(record.cues),
        )
