"""Evidence from server-graded reading and vocabulary practice."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, JSON, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.db.base import Base


class PracticeSession(Base):
    __tablename__ = "practice_sessions"
    __table_args__ = (UniqueConstraint("user_id", "source_key", name="uq_practice_source"),)

    id: Mapped[UUID] = mapped_column(Uuid(), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    source_key: Mapped[str] = mapped_column(String(64))
    word_sense_id: Mapped[int | None] = mapped_column(ForeignKey("word_senses.id", ondelete="SET NULL"))
    sentence_ref: Mapped[int | None] = mapped_column(ForeignKey("echo_sentences.id", ondelete="SET NULL"))
    article_id: Mapped[UUID | None] = mapped_column(Uuid())
    interval_days: Mapped[int | None]
    questions: Mapped[list[dict]] = mapped_column(JSON)
    reading: Mapped[dict | None] = mapped_column(JSON)
    selections: Mapped[list[int] | None] = mapped_column(JSON)
    correct_count: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
