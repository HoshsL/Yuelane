"""Request and response models for the review API."""

from datetime import datetime

from pydantic import BaseModel, Field, field_serializer

from app.core.time import iso_utc


class ReviewCardOut(BaseModel):
    """One card waiting to be reviewed, with its four interval previews."""

    card_id: int
    word_sense_id: int
    term: str
    phonetic: str | None
    pos: str | None
    definition: str
    definition_en: str | None
    context: str | None
    source: str | None
    state: str
    due_at: datetime
    stability: float
    difficulty: float
    review_count: int
    lapse_count: int
    intervals: list[str]

    @field_serializer("due_at")
    def _serialise_datetime(self, value: datetime) -> str:
        return iso_utc(value) or ""

    @classmethod
    def from_item(cls, item) -> "ReviewCardOut":
        return cls(
            card_id=item.card.id,
            word_sense_id=item.sense.id,
            term=item.lexeme.lemma,
            phonetic=item.lexeme.phonetic,
            pos=item.lexeme.pos,
            definition=item.sense.definition_zh,
            definition_en=item.sense.definition_en,
            context=item.card.context,
            source=item.card.source_title,
            state=item.card.state,
            due_at=item.card.due_at,
            stability=round(item.card.stability, 2),
            difficulty=round(item.card.difficulty, 2),
            review_count=item.card.review_count,
            lapse_count=item.card.lapse_count,
            intervals=item.intervals,
        )


class ReviewQueueOut(BaseModel):
    """The due cards plus the counters shown on the review landing page."""

    items: list[ReviewCardOut]
    due_total: int
    total_cards: int


class ReviewGradeIn(BaseModel):
    """A grade on the one-to-four scale."""

    rating: int = Field(ge=1, le=4)


class ReviewGradeOut(BaseModel):
    """What the grade changed, including why the interval is what it is."""

    card_id: int
    word_sense_id: int
    rating: int
    interval_days: float
    due_at: datetime
    state: str
    reason: str
    mastery: float
    level: int
    level_label: str
    level_changed: bool
    level_reason: str

    @field_serializer("due_at")
    def _serialise_datetime(self, value: datetime) -> str:
        return iso_utc(value) or ""


class ReviewForecastOut(BaseModel):
    """How many cards fall due on each of the coming days."""

    days: list[int]
    due_today: int
