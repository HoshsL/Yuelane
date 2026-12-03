"""Request and response models for the notebook API."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer, model_validator

from app.algorithms import tidefade
from app.core.time import as_utc, iso_utc


class VocabularyCreate(BaseModel):
    """Keep one sense.

    Three ways to name it: an existing sense id, a dictionary key, or a word the
    learner spelled out with their own definition. The last one exists because a
    local dictionary will never cover every word in an article, and a word the
    dictionary lacks must still be keepable.
    """

    word_sense_id: int | None = Field(default=None, ge=1)
    sense_key: str | None = Field(default=None, min_length=1, max_length=160)
    term: str | None = Field(default=None, min_length=1, max_length=120)
    definition: str | None = Field(default=None, min_length=1, max_length=300)
    pos: str | None = Field(default=None, max_length=16)
    article_id: UUID | None = None
    article_ref: int | None = Field(default=None, ge=1)
    source_title: str | None = Field(default=None, max_length=180)
    context: str | None = Field(default=None, max_length=600)

    @model_validator(mode="after")
    def _need_one_identifier(self) -> "VocabularyCreate":
        if self.word_sense_id is not None or self.sense_key:
            return self
        if self.term and self.definition:
            return self
        raise ValueError("需要提供 word_sense_id、sense_key，或 term 与 definition")


class VocabularyWordOut(BaseModel):
    """One notebook entry, shaped for the list and the detail drawer."""

    word_sense_id: int
    card_id: int
    term: str
    phonetic: str | None
    pos: str | None
    definition: str
    definition_en: str | None
    context: str | None
    note: str | None
    source: str | None
    article_ref: int | None
    level: int
    level_label: str
    mastery: float
    state: str
    due: bool
    due_at: datetime
    added_at: datetime
    review_count: int
    lapse_count: int

    @field_serializer("due_at", "added_at")
    def _serialise_datetime(self, value: datetime) -> str:
        return iso_utc(value) or ""

    @classmethod
    def from_row(cls, row, *, now: datetime) -> "VocabularyWordOut":
        level = row.mastery.level if row.mastery is not None else tidefade.LEVEL_FULL_GLOSS
        return cls(
            word_sense_id=row.sense.id,
            card_id=row.card.id,
            term=row.lexeme.lemma,
            phonetic=row.lexeme.phonetic,
            pos=row.lexeme.pos,
            definition=row.sense.definition_zh,
            definition_en=row.sense.definition_en,
            context=row.card.context,
            note=row.card.note,
            source=row.card.source_title,
            article_ref=row.card.article_ref,
            level=level,
            level_label=tidefade.LEVEL_LABELS[level],
            mastery=round(row.mastery.mastery, 4) if row.mastery is not None else 0.0,
            state=row.card.state,
            due=as_utc(row.card.due_at) <= as_utc(now),
            due_at=row.card.due_at,
            added_at=row.card.created_at,
            review_count=row.card.review_count,
            lapse_count=row.card.lapse_count,
        )


class VocabularyNoteIn(BaseModel):
    """A learner's own note attached to a kept sense."""

    note: str | None = Field(default=None, max_length=1200)


class VocabularyCounts(BaseModel):
    """Header totals for the whole notebook, untouched by filters."""

    all: int
    learning: int
    mastered: int
    due: int


class VocabularyPage(BaseModel):
    """One page of the notebook plus the filters the interface offers."""

    items: list[VocabularyWordOut]
    total: int
    counts: VocabularyCounts
    sources: list[str]


class VocabularyRemoved(BaseModel):
    removed: bool
