"""Contracts for reader annotations and saved sentences."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.core.time import iso_utc


class SentenceRef(BaseModel):
    """Locate a sentence by its position inside a stored paragraph."""

    paragraph_index: int = Field(ge=0, le=120_000)
    sentence_index: int = Field(ge=0, le=2_000)


class AnnotationIn(SentenceRef):
    start_offset: int = Field(ge=0, le=20_000)
    end_offset: int = Field(ge=1, le=20_000)
    kind: str = Field(default="highlight", pattern="^(highlight|underline|note)$")
    note: str | None = Field(default=None, max_length=1200)


class AnnotationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    article_id: UUID
    article_ref: int
    paragraph_index: int
    sentence_id: UUID
    start_offset: int
    end_offset: int
    kind: str
    note: str | None
    created_at: datetime

    @field_serializer("created_at")
    def _serialise(self, value: datetime) -> str:
        return iso_utc(value) or ""


class AnnotationPage(BaseModel):
    items: list[AnnotationOut]


class FavoriteSentenceIn(SentenceRef):
    text: str = Field(min_length=1, max_length=4000)
    translation: str | None = Field(default=None, max_length=4000)


class FavoriteSentenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    article_id: UUID
    article_ref: int
    paragraph_index: int
    sentence_id: UUID
    text: str
    translation: str | None
    created_at: datetime

    @field_serializer("created_at")
    def _serialise(self, value: datetime) -> str:
        return iso_utc(value) or ""


class FavoriteSentencePage(BaseModel):
    items: list[FavoriteSentenceOut]


class TranslateIn(BaseModel):
    sentence: str = Field(min_length=1, max_length=3000)


class TranslateOut(BaseModel):
    translation: str
    note: str
