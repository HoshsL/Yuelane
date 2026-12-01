"""Request and response models for the ContextEcho API."""

from uuid import UUID

from pydantic import BaseModel, Field


class SentenceIndexItem(BaseModel):
    """One sentence to add to the echo index."""

    article_id: UUID
    sentence_id: UUID
    text: str = Field(min_length=1, max_length=5000)
    difficulty_score: float = Field(default=50.0, ge=0.0, le=100.0)


class SentenceIndexCreate(BaseModel):
    """A batch of sentences to index."""

    items: list[SentenceIndexItem] = Field(min_length=1, max_length=500)


class SentenceIndexResult(BaseModel):
    """How many sentences were indexed."""

    indexed: int


class EchoCandidateOut(BaseModel):
    """A sentence offering a new context for a word sense."""

    sentence_ref: int
    article_id: UUID
    sentence_id: UUID
    text: str
    difficulty_score: float
    confidence: float
    score: float
    reason: str


class EchoCandidatesOut(BaseModel):
    """Ranked candidates; empty when no unfamiliar context exists."""

    word_sense_id: int
    candidates: list[EchoCandidateOut]


class SenseCandidatesOut(BaseModel):
    """Candidates for one due sense."""

    word_sense_id: int
    candidates: list[EchoCandidateOut]


class EchoBatchOut(BaseModel):
    """Candidates for several due senses, with coverage."""

    items: list[SenseCandidatesOut]
    requested: int
    covered: int
    missing: list[int]
    note: str


class EchoAttemptCreate(BaseModel):
    """The user's answer on a re-encountered sense."""

    word_sense_id: int = Field(ge=1)
    sentence_ref: int = Field(ge=1)
    correct: bool


class EchoAttemptOut(BaseModel):
    """The mastery state after the attempt."""

    word_sense_id: int
    correct: bool
    mastery: float
    level: int
    level_label: str
    state: str
    reason: str
