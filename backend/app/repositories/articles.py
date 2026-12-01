"""Queries for the local article library."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.article import Article, LocalReadingState, Paragraph
from app.schemas.article import Topic


def list_articles(
    db: Session, *, query: str, topic: Topic | None, bookmarked: bool, limit: int, offset: int
) -> list[Article]:
    statement = select(Article).order_by(Article.id.desc())
    if topic is not None:
        statement = statement.where(Article.topic == topic.value)
    if bookmarked:
        statement = statement.where(Article.reading.has(LocalReadingState.bookmarked.is_(True)))
    if query:
        statement = statement.where(or_(
            Article.title.icontains(query, autoescape=True),
            Article.author.icontains(query, autoescape=True),
            Article.source.icontains(query, autoescape=True),
        ))
    return list(db.scalars(statement.limit(limit).offset(offset)))


def editorial_articles(db: Session) -> list[Article]:
    statement = select(Article).where(Article.edition_rank.is_not(None)).order_by(Article.edition_rank)
    return list(db.scalars(statement.limit(4)))


def has_paragraph(db: Session, article_id: int, index: int) -> bool:
    return db.get(Paragraph, (article_id, index)) is not None
