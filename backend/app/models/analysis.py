"""Persistence models for reusable analyses and learning assessments."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, Float, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class AnalysisCache(Base):
    """A reusable result keyed by feature and normalized input hash."""

    __tablename__ = "analysis_cache"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    feature: Mapped[str] = mapped_column(String(32), index=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    provider: Mapped[str] = mapped_column(String(64))
    result_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class IndependenceAssessment(Base):
    """A timestamped internal reading-independence assessment."""

    __tablename__ = "independence_assessment"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    learner_key: Mapped[str] = mapped_column(String(64), index=True)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    unaided_accuracy: Mapped[float] = mapped_column(Float)
    vocabulary_coverage: Mapped[float] = mapped_column(Float)
    reading_speed_wpm: Mapped[float] = mapped_column(Float)
    transfer_accuracy: Mapped[float] = mapped_column(Float)
    assistance_dependency: Mapped[float] = mapped_column(Float)
    score: Mapped[float] = mapped_column(Float)
    band: Mapped[str] = mapped_column(String(32))
    dimensions_json: Mapped[dict] = mapped_column(JSON)
    note: Mapped[str] = mapped_column(Text, default="")
