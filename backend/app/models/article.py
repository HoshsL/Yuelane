"""Public article content and single-user local reading state."""

from datetime import datetime
from typing import ClassVar
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        UniqueConstraint("uid", name="uq_articles_uid"),
        Index(
            "uq_articles_original_url_shared",
            "original_url",
            unique=True,
            sqlite_where=text(
                "original_url IS NOT NULL AND owner_id IS NULL AND deleted_at IS NULL"
            ),
            postgresql_where=text(
                "original_url IS NOT NULL AND owner_id IS NULL AND deleted_at IS NULL"
            ),
        ),
        Index(
            "uq_articles_original_url_owner",
            "owner_id",
            "original_url",
            unique=True,
            sqlite_where=text(
                "original_url IS NOT NULL AND owner_id IS NOT NULL AND deleted_at IS NULL"
            ),
            postgresql_where=text(
                "original_url IS NOT NULL AND owner_id IS NOT NULL AND deleted_at IS NULL"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), default=uuid4)
    owner_id: Mapped[int | None] = mapped_column(index=True)
    title: Mapped[str] = mapped_column(String(180))
    source: Mapped[str | None] = mapped_column(String(120))
    author: Mapped[str | None] = mapped_column(String(120))
    topic: Mapped[str] = mapped_column(String(24))
    intro: Mapped[str | None] = mapped_column(String(320))
    cover_key: Mapped[str | None] = mapped_column(String(40))
    cover_url: Mapped[str | None] = mapped_column(String(2048))
    edition_rank: Mapped[int | None] = mapped_column(unique=True)
    reading_minutes: Mapped[int]
    origin: Mapped[str] = mapped_column(String(16), default="imported")
    difficulty: Mapped[str | None] = mapped_column(String(16))
    difficulty_score: Mapped[int | None]
    original_url: Mapped[str | None] = mapped_column(String(2048))
    group_id: Mapped[int | None] = mapped_column(ForeignKey("article_groups.id"))
    archived: Mapped[bool] = mapped_column(default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime())

    paragraphs: Mapped[list["Paragraph"]] = relationship(
        order_by="Paragraph.position", cascade="all, delete-orphan"
    )
    # Reading state belongs to a profile, so it cannot hang off the article as a
    # relationship. The repository loads it for the acting profile and attaches
    # it before serialisation.
    reading: ClassVar["LocalReadingState | None"] = None

    @property
    def has_history(self) -> bool:
        return self.reading is not None and (
            self.reading.last_read_at is not None or self.reading.fraction > 0
        )


class ArticleGroup(Base):
    __tablename__ = "article_groups"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_article_groups_owner_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(48))
    owner_id: Mapped[int] = mapped_column(default=0)


class Paragraph(Base):
    __tablename__ = "article_paragraphs"

    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)


class LocalReadingState(Base):
    __tablename__ = "local_reading_state"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True)
    paragraph_index: Mapped[int] = mapped_column(default=0)
    paragraph_offset: Mapped[float] = mapped_column(Float, default=0.0)
    fraction: Mapped[float] = mapped_column(Float, default=0.0)
    bookmarked: Mapped[bool] = mapped_column(default=False)
    last_read_at: Mapped[datetime | None] = mapped_column(DateTime())
