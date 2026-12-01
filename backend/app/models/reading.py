"""Reading time recorded per article and calendar day.

The reader reports foreground time in small increments. Rows are keyed by
``(user_id, article_ref, day)`` so a session stays a single row per day instead
of growing with every heartbeat.

``day`` is the learner's local calendar date, supplied by the client: the server
cannot know which time zone the reader is in, and a study calendar is meaningful
only in local days.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.db.base import Base


class ReadingSession(Base):
    """Accumulated reading seconds for one article on one local day."""

    __tablename__ = "reading_sessions"
    __table_args__ = (
        UniqueConstraint("user_id", "article_ref", "day", name="uq_reading_session_day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    article_ref: Mapped[int] = mapped_column(Integer, index=True)
    article_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), default=None)
    day: Mapped[str] = mapped_column(String(10), index=True)
    seconds: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
