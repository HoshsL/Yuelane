"""Contracts for locally generated exercises and their scored results."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, StrictInt

PracticeKind = Literal["reading", "transfer", "retention"]


class PracticeStart(BaseModel):
    kind: PracticeKind


class PracticeQuestion(BaseModel):
    prompt: str
    context: str
    options: list[str]


class PracticeReading(BaseModel):
    title: str
    source: str | None
    paragraphs: list[str]


class PracticeExercise(BaseModel):
    id: UUID
    kind: PracticeKind
    interval_days: int | None
    reading: PracticeReading | None
    questions: list[PracticeQuestion]


class PracticeSubmit(BaseModel):
    selections: list[StrictInt] = Field(min_length=1, max_length=3)


class PracticeResult(BaseModel):
    id: UUID
    kind: PracticeKind
    interval_days: int | None
    submitted_at: datetime
    correct: int
    total: int


class PracticeFeedback(BaseModel):
    selected: int
    answer: int
    evidence: str


class PracticeSubmission(PracticeResult):
    feedback: list[PracticeFeedback]
