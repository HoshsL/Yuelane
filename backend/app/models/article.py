"""Public article content and single-user local reading state."""

from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(180))
    source: Mapped[str | None] = mapped_column(String(120))
    author: Mapped[str | None] = mapped_column(String(120))
    topic: Mapped[str] = mapped_column(String(24))
    intro: Mapped[str | None] = mapped_column(String(320))
    cover_key: Mapped[str | None] = mapped_column(String(40))
    edition_rank: Mapped[int | None] = mapped_column(unique=True)
    reading_minutes: Mapped[int]

    paragraphs: Mapped[list["Paragraph"]] = relationship(
        order_by="Paragraph.position", cascade="all, delete-orphan"
    )
    reading: Mapped["LocalReadingState"] = relationship(
        lazy="joined", cascade="all, delete-orphan"
    )


class Paragraph(Base):
    __tablename__ = "article_paragraphs"

    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)


class LocalReadingState(Base):
    __tablename__ = "local_reading_state"

    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True)
    paragraph_index: Mapped[int] = mapped_column(default=0)
    paragraph_offset: Mapped[float] = mapped_column(Float, default=0.0)
    fraction: Mapped[float] = mapped_column(Float, default=0.0)
    bookmarked: Mapped[bool] = mapped_column(default=False)
