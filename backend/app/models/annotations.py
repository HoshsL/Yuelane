"""Reader-owned annotations and saved sentences.

These rows belong to a learner, not to an article: deleting or archiving an
article never removes the reader's own notes. Article and sentence references
are kept as UUIDs plus an integer article key for linking back to the reader.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.db.base import Base


class Annotation(Base):
    """A highlight, underline or personal note inside one sentence."""

    __tablename__ = "annotations"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "sentence_id",
            "start_offset",
            "end_offset",
            "kind",
            name="uq_annotation_location",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    article_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    article_ref: Mapped[int] = mapped_column(Integer, index=True)
    paragraph_index: Mapped[int] = mapped_column(Integer)
    sentence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16), default="highlight")
    note: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class FavoriteSentence(Base):
    """A sentence the learner marked for later, with its local gloss."""

    __tablename__ = "favorite_sentences"
    __table_args__ = (
        UniqueConstraint("user_id", "sentence_id", name="uq_favorite_sentence"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    article_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    article_ref: Mapped[int] = mapped_column(Integer, index=True)
    paragraph_index: Mapped[int] = mapped_column(Integer)
    sentence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    text: Mapped[str] = mapped_column(Text)
    translation: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
