"""Lexical data owned by the differentiation module.

``WordSense`` is the learning unit: "address a problem" and "a postal address"
are separate rows, so mastery can diverge. ``WordOccurrence`` records where a
sense appeared in a sentence.

Article and sentence storage belongs to the reading module. Occurrences
therefore hold ``article_id`` and ``sentence_id`` as UUIDs without
foreign keys; the differentiation module never creates or deletes articles.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import utcnow
from app.db.base import Base


class Lexeme(Base):
    """A word form together with its part of speech."""

    __tablename__ = "lexemes"
    __table_args__ = (UniqueConstraint("lemma", "pos", name="uq_lexeme_lemma_pos"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lemma: Mapped[str] = mapped_column(String(120), index=True)
    pos: Mapped[str | None] = mapped_column(String(16), default=None)
    phonetic: Mapped[str | None] = mapped_column(String(120), default=None)

    senses: Mapped[list["WordSense"]] = relationship(
        back_populates="lexeme", cascade="all, delete-orphan", passive_deletes=True
    )


class WordSense(Base):
    """One meaning of a lexeme, identified by a stable sense key."""

    __tablename__ = "word_senses"
    __table_args__ = (UniqueConstraint("sense_key", name="uq_word_sense_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lexeme_id: Mapped[int] = mapped_column(
        ForeignKey("lexemes.id", ondelete="CASCADE"), index=True
    )
    sense_key: Mapped[str] = mapped_column(String(160))
    definition_zh: Mapped[str] = mapped_column(Text)
    definition_en: Mapped[str | None] = mapped_column(Text, default=None)
    source: Mapped[str] = mapped_column(String(40), default="seed")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    lexeme: Mapped[Lexeme] = relationship(back_populates="senses")


class WordOccurrence(Base):
    """One appearance of a word sense in a sentence.

    ``start_offset`` and ``end_offset`` are relative to the sentence text.
    """

    __tablename__ = "word_occurrences"
    __table_args__ = (
        UniqueConstraint(
            "article_id",
            "sentence_id",
            "word_sense_id",
            "start_offset",
            name="uq_word_occurrence_location",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    sentence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    word_sense_id: Mapped[int] = mapped_column(
        ForeignKey("word_senses.id", ondelete="CASCADE"), index=True
    )
    surface: Mapped[str] = mapped_column(String(120))
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
