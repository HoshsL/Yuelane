"""Request and response models for the LexiDNA API."""

from uuid import UUID

from pydantic import BaseModel, Field


class ResolveRequest(BaseModel):
    """Resolve a surface form against the dictionary using its sentence."""

    sentence: str = Field(min_length=1, max_length=5000)
    surface: str = Field(min_length=1, max_length=120)
    article_id: UUID | None = None
    sentence_id: UUID | None = None
    start_offset: int | None = Field(default=None, ge=0)
    end_offset: int | None = Field(default=None, ge=0)


class SenseCandidateOut(BaseModel):
    """One candidate sense and the evidence supporting it."""

    sense_key: str
    pos: str | None
    definition_zh: str
    definition_en: str | None
    hits: int
    confidence: float


class ResolveResponse(BaseModel):
    """The resolution outcome; ``ambiguous`` means no sense was chosen."""

    surface: str
    lemma: str
    chosen_sense_key: str | None
    confidence: float
    ambiguous: bool
    reason: str
    word_sense_id: int | None = None
    kept: bool = False
    candidates: list[SenseCandidateOut]


class OccurrenceCreate(BaseModel):
    """Persist that a sentence used a particular sense."""

    sense_key: str = Field(min_length=1, max_length=160)
    article_id: UUID
    sentence_id: UUID
    surface: str = Field(min_length=1, max_length=120)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class OccurrenceOut(BaseModel):
    """A stored occurrence."""

    id: int
    word_sense_id: int
    sense_key: str
    article_id: UUID
    sentence_id: UUID
    surface: str
    start_offset: int
    end_offset: int
    confidence: float


class MarkOut(BaseModel):
    """How one occurrence should be rendered for this user right now."""

    occurrence_id: int
    word_sense_id: int
    sense_key: str
    lemma: str
    surface: str
    sentence_id: UUID
    start_offset: int
    end_offset: int
    level: int
    level_label: str
    hint: str | None
    state: str


class SenseMarksOut(BaseModel):
    """Every known occurrence of an article with its assistance level."""

    article_id: UUID
    marks: list[MarkOut]
    level_counts: dict[str, int]


class ParagraphMarkOut(BaseModel):
    """One marked word placed in its paragraph, with its assistance level."""

    word_sense_id: int | None
    sense_key: str | None
    lemma: str
    surface: str
    paragraph_index: int
    start: int
    end: int
    level: int
    level_label: str
    hint: str | None
    kept: bool
    reason: str | None = None


class ArticleMarksOut(BaseModel):
    """Marks spliced onto paragraph offsets, ready for the reader to render."""

    article_id: UUID
    marks: list[ParagraphMarkOut]
    level_counts: dict[str, int]


class SenseOut(BaseModel):
    """A stored word sense."""

    id: int
    sense_key: str
    lemma: str
    pos: str | None
    definition_zh: str
    definition_en: str | None
    source: str


class AnnotateSentenceIn(BaseModel):
    """One sentence submitted for annotation."""

    sentence_id: UUID
    text: str = Field(min_length=1, max_length=5000)


class AnnotateRequest(BaseModel):
    """Annotate a batch of sentences; optionally store the occurrences."""

    article_id: UUID
    sentences: list[AnnotateSentenceIn] = Field(min_length=1, max_length=200)
    persist: bool = False
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class AnnotationOut(BaseModel):
    """A word the dictionary can name, with its resolved sense."""

    sentence_id: UUID
    surface: str
    lemma: str
    start_offset: int
    end_offset: int
    sense_key: str | None
    confidence: float
    ambiguous: bool
    reason: str


class AnnotateResponse(BaseModel):
    """Annotations plus how many occurrences were stored."""

    article_id: UUID
    annotations: list[AnnotationOut]
    persisted: int


class SenseEntryOut(BaseModel):
    """A dictionary entry exposed for debugging and manual confirmation."""

    sense_key: str
    lemma: str
    pos: str | None
    definition_zh: str
    definition_en: str | None
    cues: list[str]
