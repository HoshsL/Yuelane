"""Queries for the local article library."""

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.article import Article, LocalReadingState, Paragraph
from app.schemas.article import Difficulty, Duration, Origin, Topic


def article_scope(user_id: int):
    alive = Article.deleted_at.is_(None)
    if not get_settings().auth_required:
        return and_(alive, Article.owner_id.is_(None))
    return and_(
        alive,
        or_(
            Article.owner_id == user_id,
            and_(Article.owner_id.is_(None), Article.origin == Origin.ONLINE.value),
        ),
    )


def group_owner(user_id: int) -> int:
    return user_id if get_settings().auth_required else 0


def list_articles(
    db: Session, *, user_id: int, query: str, topic: Topic | None, bookmarked: bool,
    limit: int, offset: int, origin: Origin | None = None, difficulty: Difficulty | None = None,
    duration: Duration | None = None, group_id: int | None = None,
    archived: bool = False,
) -> list[Article]:
    statement = select(Article).where(
        article_scope(user_id), Article.archived.is_(archived)
    ).order_by(Article.id.desc())
    if topic is not None:
        statement = statement.where(Article.topic == topic.value)
    if bookmarked:
        statement = statement.join(
            LocalReadingState,
            and_(
                LocalReadingState.article_id == Article.id,
                LocalReadingState.user_id == user_id,
            ),
        ).where(LocalReadingState.bookmarked.is_(True))
    if origin:
        statement = statement.where(Article.origin == origin.value)
    if difficulty:
        statement = statement.where(Article.difficulty == difficulty.value)
    if duration == Duration.SHORT:
        statement = statement.where(Article.reading_minutes < 5)
    elif duration == Duration.MEDIUM:
        statement = statement.where(Article.reading_minutes.between(5, 10))
    elif duration == Duration.LONG:
        statement = statement.where(Article.reading_minutes > 10)
    if group_id is not None:
        statement = statement.where(
            Article.origin == Origin.IMPORTED.value,
            Article.group_id == (group_id or None),
        )
    if query:
        statement = statement.where(or_(
            Article.title.icontains(query, autoescape=True),
            Article.author.icontains(query, autoescape=True),
            Article.source.icontains(query, autoescape=True),
        ))
    return list(db.scalars(statement.limit(limit).offset(offset)))


def editorial_articles(db: Session) -> list[Article]:
    statement = select(Article).where(
        Article.edition_rank.is_not(None), article_scope(0), Article.archived.is_(False),
    ).order_by(Article.edition_rank)
    return list(db.scalars(statement.limit(4)))


def last_unfinished(db: Session, *, user_id: int) -> Article | None:
    return db.scalar(
        select(Article)
        .join(
            LocalReadingState,
            and_(
                LocalReadingState.article_id == Article.id,
                LocalReadingState.user_id == user_id,
            ),
        )
        .where(article_scope(user_id), Article.archived.is_(False), LocalReadingState.fraction > 0, LocalReadingState.fraction < 1)
        .order_by(LocalReadingState.last_read_at.desc().nulls_last(), Article.id.desc())
        .limit(1)
    )


def unread_articles(*, user_id: int) -> Select[tuple[Article]]:
    return select(Article).outerjoin(
        LocalReadingState,
        and_(LocalReadingState.article_id == Article.id, LocalReadingState.user_id == user_id),
    ).where(
        article_scope(user_id),
        Article.archived.is_(False),
        or_(LocalReadingState.article_id.is_(None), LocalReadingState.fraction == 0),
    ).order_by(Article.id.desc())


def has_paragraph(db: Session, article_id: int, index: int) -> bool:
    return db.get(Paragraph, (article_id, index)) is not None


def attach_reading(db: Session, *, user_id: int, articles: list[Article]) -> None:
    """Attach each article's reading state for the acting profile.

    Articles without a row get a transient default, so serialisation never has to
    special-case a profile that has not opened an article yet.
    """
    ids = [article.id for article in articles if article.id is not None]
    states = {}
    if ids:
        rows = db.scalars(
            select(LocalReadingState).where(
                LocalReadingState.user_id == user_id,
                LocalReadingState.article_id.in_(ids),
            )
        )
        states = {row.article_id: row for row in rows}
    for article in articles:
        article.reading = states.get(article.id) or LocalReadingState(
            user_id=user_id,
            article_id=article.id,
            paragraph_index=0,
            paragraph_offset=0.0,
            fraction=0.0,
            bookmarked=False,
        )


def ensure_reading_state(db: Session, *, user_id: int, article_id: int) -> LocalReadingState:
    """Return the profile's reading row for an article, creating it on demand."""
    state = db.get(LocalReadingState, (user_id, article_id))
    if state is None:
        state = LocalReadingState(user_id=user_id, article_id=article_id)
        db.add(state)
        db.flush()
    return state
