"""Private learning data owned by the differentiation module.

Both tables are keyed by ``user_id``. The local edition uses the provisioned
local user; once authentication exists the server derives the id from the
verified session. No foreign key to a users table is declared because the user
system is not part of this module.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.db.base import Base


class UserSenseMastery(Base):
    """Mastery and assistance level for one word sense of one user."""

    __tablename__ = "user_sense_mastery"
    __table_args__ = (
        UniqueConstraint("user_id", "word_sense_id", name="uq_mastery_user_sense"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    word_sense_id: Mapped[int] = mapped_column(
        ForeignKey("word_senses.id", ondelete="CASCADE"), index=True
    )
    mastery: Mapped[float] = mapped_column(Float, default=0.0)
    level: Mapped[int] = mapped_column(Integer, default=0)
    consecutive_up: Mapped[int] = mapped_column(Integer, default=0)
    last_change_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class AssistanceRecord(Base):
    """Why an assistance level changed, kept for explainability."""

    __tablename__ = "assistance_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    word_sense_id: Mapped[int] = mapped_column(
        ForeignKey("word_senses.id", ondelete="CASCADE"), index=True
    )
    from_level: Mapped[int] = mapped_column(Integer)
    to_level: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SenseEventLog(Base):
    """Every mastery event, so a level can be re-derived from history."""

    __tablename__ = "sense_event_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    word_sense_id: Mapped[int] = mapped_column(
        ForeignKey("word_senses.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    article_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), default=None)
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
