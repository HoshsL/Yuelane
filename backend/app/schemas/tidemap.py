"""Request and response models for the TideMap API."""

from uuid import UUID

from pydantic import BaseModel, Field


class ParagraphEventCreate(BaseModel):
    """One paragraph-level signal reported by the reader.

    The reader addresses paragraphs by position; the server derives the stable
    paragraph id from the article and that position.
    """

    paragraph_index: int = Field(ge=0, le=120_000)
    event_type: str = Field(min_length=1, max_length=40)
    word_sense_id: int | None = None
    dwell_seconds: float | None = Field(default=None, ge=0.0, le=86_400.0)


class ParagraphEventOut(BaseModel):
    """The stored signal."""

    id: int
    article_id: UUID
    paragraph_index: int
    event_type: str
    word_sense_id: int | None
    dwell_seconds: float | None


class TopSenseOut(BaseModel):
    """A word sense looked up in a paragraph, with its count."""

    word_sense_id: int
    lemma: str
    sense_key: str
    count: int


class ParagraphSignalOut(BaseModel):
    """One paragraph's difficulty signal and the evidence behind it."""

    paragraph_index: int
    lookups: int
    explain_requests: int
    repeat_reads: int
    dwell_seconds: float
    excluded_dwells: int
    difficulty_signal: float
    evidence: dict[str, float]
    top_senses: list[TopSenseOut]


class TideMapOut(BaseModel):
    """The paragraph difficulty distribution of one article."""

    article_id: UUID
    paragraphs: list[ParagraphSignalOut]
    excluded_dwells: int
    note: str
