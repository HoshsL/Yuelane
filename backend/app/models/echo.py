"""The sentence index behind ContextEcho.

ContextEcho needs to find a sentence that uses a specific word sense in a
context the user has not met yet. It therefore keeps its own inverted index of
sentence text and lemmas, fed by whichever module owns the articles.

The index stores sentence text and derived lemmas, not articles: ownership of
article content stays with the reading module.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.db.base import Base


class EchoSentence(Base):
    """One indexed sentence, keyed by its place in the reading module."""

    __tablename__ = "echo_sentences"
    __table_args__ = (
        UniqueConstraint("article_id", "sentence_id", name="uq_echo_sentence_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    sentence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    text: Mapped[str] = mapped_column(Text)
    difficulty_score: Mapped[float] = mapped_column(Float, default=50.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EchoLemma(Base):
    """Inverted index entry: a lemma occurring in an indexed sentence."""

    __tablename__ = "echo_lemmas"
    __table_args__ = (
        UniqueConstraint("sentence_ref", "lemma", name="uq_echo_lemma_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sentence_ref: Mapped[int] = mapped_column(
        ForeignKey("echo_sentences.id", ondelete="CASCADE"), index=True
    )
    lemma: Mapped[str] = mapped_column(String(120), index=True)


class EchoSeen(Base):
    """A sentence already put in front of this user, so it is not reused."""

    __tablename__ = "echo_seen"
    __table_args__ = (
        UniqueConstraint("user_id", "sentence_ref", name="uq_echo_seen_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    sentence_ref: Mapped[int] = mapped_column(
        ForeignKey("echo_sentences.id", ondelete="CASCADE"), index=True
    )
    word_sense_id: Mapped[int] = mapped_column(
        ForeignKey("word_senses.id", ondelete="CASCADE"), index=True
    )
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
