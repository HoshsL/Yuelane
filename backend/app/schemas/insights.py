"""Response models for the study report API."""

from datetime import date, datetime, timedelta
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.user import StudyGoals


class ReadingTimeIn(BaseModel):
    """A chunk of foreground reading time reported by the reader."""

    article_ref: int = Field(ge=1)
    article_id: UUID | None = None
    day: date
    seconds: int = Field(ge=1, le=3600)

    @field_validator("day")
    @classmethod
    def _plausible(cls, value: date) -> date:
        # One day of slack: the client reports its own local date, which can be
        # ahead of the server's when the two sit in different time zones.
        if value > datetime.now().date() + timedelta(days=1):
            raise ValueError("阅读日期不能晚于今天")
        return value


class DayStatOut(BaseModel):
    """One calendar day of reading and reviewing."""

    date: str
    minutes: int
    reviewed: int
    retained: int
    words: int
    lookups: int = 0
    words_read: int = 0
    wpm: int = 0
    interruptions: int = 0
    article_ids: list[int]


class RecentArticleOut(BaseModel):
    """An article the learner opened recently."""

    id: int
    title: str
    source: str | None
    progress: int
    date: str


class SkillOut(BaseModel):
    """One axis of the ability picture, with the evidence behind it."""

    label: str
    score: int
    hint: str
    has_sample: bool


class SpeedPointOut(BaseModel):
    """One day's measured reading speed."""

    date: str
    wpm: int


class ReportOut(BaseModel):
    days: list[DayStatOut]
    articles: list[RecentArticleOut]
    skills: list[SkillOut]
    forecast: list[int]
    total_cards: int
    due_today: int
    goals: StudyGoals
    streak_days: int
    goal_met_days: int
    lookup_density: float
    reading_speed_trend: list[SpeedPointOut]
