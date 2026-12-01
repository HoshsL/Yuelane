"""Request and response models for the TideMap API."""

from pydantic import BaseModel, Field


class ParagraphEventCreate(BaseModel):
    """One paragraph-level signal reported by the reader."""

    paragraph_id: int = Field(ge=1)
    event_type: str = Field(min_length=1, max_length=40)
    word_sense_id: int | None = None
    dwell_seconds: float | None = Field(default=None, ge=0.0, le=86_400.0)


class ParagraphEventOut(BaseModel):
    """The stored signal."""

    id: int
    article_id: int
    paragraph_id: int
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

    paragraph_id: int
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

    article_id: int
    paragraphs: list[ParagraphSignalOut]
    excluded_dwells: int
    note: str
