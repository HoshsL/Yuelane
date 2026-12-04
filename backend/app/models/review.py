"""Review scheduling data for the local learner.

A card exists because the learner deliberately kept a word sense. It carries the
FSRS memory state (stability, difficulty, due date) and enough provenance to show
the word in its original context.

The article reference is stored twice on purpose: ``article_id`` is the UUID the
differentiation module already uses everywhere, and ``article_ref`` is the
reading module's integer key, kept only so the interface can link back to the
reader. Neither is a foreign key: a card belongs to the learner, so deleting an
article must not delete the card.

Every schedule change is appended to ``review_logs``; the card's state can be
re-derived from that history.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import utcnow
from app.db.base import Base


class ReviewCard(Base):
    """One learner's review state for one word sense."""

    __tablename__ = "review_cards"
    __table_args__ = (UniqueConstraint("user_id", "word_sense_id", name="uq_review_card_sense"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    word_sense_id: Mapped[int] = mapped_column(
        ForeignKey("word_senses.id", ondelete="CASCADE"), index=True
    )

    article_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), default=None, index=True)
    article_ref: Mapped[int | None] = mapped_column(Integer, default=None)
    source_title: Mapped[str | None] = mapped_column(String(180), default=None)
    context: Mapped[str | None] = mapped_column(Text, default=None)

    state: Mapped[str] = mapped_column(String(16), default="new")
    stability: Mapped[float] = mapped_column(Float, default=0.0)
    difficulty: Mapped[float] = mapped_column(Float, default=0.0)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    last_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    lapse_count: Mapped[int] = mapped_column(Integer, default=0)
    scheduled_days: Mapped[float] = mapped_column(Float, default=0.0)
    suspended: Mapped[bool] = mapped_column(default=False)
    note: Mapped[str | None] = mapped_column(Text, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    logs: Mapped[list["ReviewLog"]] = relationship(
        back_populates="card", cascade="all, delete-orphan", passive_deletes=True
    )


class ReviewLog(Base):
    """One graded review, kept so the interval can be explained later."""

    __tablename__ = "review_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    card_id: Mapped[int] = mapped_column(
        ForeignKey("review_cards.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    word_sense_id: Mapped[int] = mapped_column(Integer, index=True)
    rating: Mapped[int] = mapped_column(Integer)
    state_before: Mapped[str] = mapped_column(String(16))
    state_after: Mapped[str] = mapped_column(String(16))
    elapsed_days: Mapped[float] = mapped_column(Float, default=0.0)
    scheduled_days: Mapped[float] = mapped_column(Float, default=0.0)
    stability_after: Mapped[float] = mapped_column(Float, default=0.0)
    difficulty_after: Mapped[float] = mapped_column(Float, default=0.0)
    retrievability: Mapped[float | None] = mapped_column(Float, default=None)
    reason: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    card: Mapped[ReviewCard] = relationship(back_populates="logs")
