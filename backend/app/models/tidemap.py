"""Paragraph-level reading behaviour collected for TideMap.

The reading module owns article text, progress and session timing. This module
owns only the paragraph-level signals TideMap needs, so that difficulty is
derived from behaviour rather than from article content.

``article_id`` and ``paragraph_id`` are UUID references without foreign keys: the
differentiation module neither creates nor deletes articles.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.db.base import Base

EVENT_PARAGRAPH_ENTER = "paragraph_enter"
EVENT_PARAGRAPH_EXIT = "paragraph_exit"
EVENT_LOOKUP = "lookup"
EVENT_EXPLAIN = "explain_request"
EVENT_REPEAT_READ = "repeat_read"

PARAGRAPH_EVENT_TYPES = (
    EVENT_PARAGRAPH_ENTER,
    EVENT_PARAGRAPH_EXIT,
    EVENT_LOOKUP,
    EVENT_EXPLAIN,
    EVENT_REPEAT_READ,
)


class ParagraphEvent(Base):
    """One behavioural signal observed while reading one paragraph."""

    __tablename__ = "paragraph_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    article_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    paragraph_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    word_sense_id: Mapped[int | None] = mapped_column(
        ForeignKey("word_senses.id", ondelete="SET NULL"), default=None, index=True
    )
    dwell_seconds: Mapped[float | None] = mapped_column(Float, default=None)
    client_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
