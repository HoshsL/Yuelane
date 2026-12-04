"""Request and response models for local profiles."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.core.time import iso_utc


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime
    onboarded_at: datetime | None

    @field_serializer("created_at", "onboarded_at")
    def _serialise_datetime(self, value: datetime | None) -> str | None:
        return iso_utc(value)


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class StudyGoals(BaseModel):
    """Daily learning targets kept in the profile settings."""

    daily_minutes: int = Field(default=20, ge=1, le=240)
    daily_words: int = Field(default=5, ge=1, le=100)
    daily_articles: int = Field(default=1, ge=1, le=20)
    reminder_enabled: bool = False
    reminder_time: str = Field(default="09:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class UserSettingsIn(BaseModel):
    """Settings written by onboarding and the profile page."""

    level_baseline: dict | None = None
    feeds: list[dict] | None = None
    ai: dict | None = None
    survey: dict[str, str] | None = None
    goals: StudyGoals | None = None
    onboarded: bool = False


class UserMeOut(BaseModel):
    profile: UserOut
    settings: dict
    goals: StudyGoals
    feeds: list[dict]
    feeds_from_profile: bool


class BaselineItem(BaseModel):
    sense_key: str = Field(min_length=1, max_length=160)
    level: int = Field(ge=0, le=3)


class BaselineIn(BaseModel):
    """Self-assessed senses used to initialise the assistance levels."""

    assessments: list[BaselineItem] = Field(default_factory=list, max_length=40)
    summary: dict = Field(default_factory=dict)


class BaselineOut(BaseModel):
    applied: int


class FirstUserIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    survey: dict = Field(default_factory=dict)
    feeds: list[dict] = Field(default_factory=list, max_length=5)
