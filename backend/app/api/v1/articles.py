"""Local article library, bookmark and progress endpoints."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.identity import LOCAL_USER_ID
from app.db.session import get_db
from app.algorithms import tidefade
from app.models.article import Article, ArticleGroup, LocalReadingState
from app.repositories import articles
from app.schemas.article import (
    ArticleDetail,
    ArticleImport,
    ArticlePage,
    ArticleSummary,
    BookmarkChange,
    Difficulty,
    DiscoveryReading,
    Duration,
    EditorialEdition,
    FeedRefresh,
    GroupChange,
    GroupCreate,
    GroupSummary,
    Origin,
    ReadingPosition,
    ReadingState,
    Topic,
)
from app.schemas.lexicon import ArticleMarksOut, ParagraphMarkOut
from app.services import reading_integration, reading_marks
from app.services.articles import prepare_article, reading_sentences
from app.services.article_feeds import refresh_feeds

router = APIRouter(prefix="/articles", tags=["articles"])
Database = Annotated[Session, Depends(get_db)]
ArticleID = Annotated[int, Path(gt=0, le=2_147_483_647)]


@router.get("/editorial", response_model=EditorialEdition)
def get_edition(db: Database) -> EditorialEdition:
    items = [ArticleSummary.model_validate(article) for article in articles.editorial_articles(db)]
    return EditorialEdition(featured=items[0] if items else None, picks=items[1:])


@router.get("/discovery", response_model=DiscoveryReading)
def get_discovery(db: Database) -> DiscoveryReading:
    recommendation, continuation = articles.discovery_reading(db)
    return DiscoveryReading(
        recommended=ArticleSummary.model_validate(recommendation) if recommendation else None,
        continuation=ArticleSummary.model_validate(continuation) if continuation else None,
        feeds_configured=bool(get_settings().article_feeds),
    )


@router.post("/online/refresh", response_model=FeedRefresh)
def refresh_online_articles(db: Database) -> FeedRefresh:
    added, failed = refresh_feeds(db, get_settings().article_feeds)
    return FeedRefresh(added=added, failed=failed)


@router.get("/groups", response_model=list[GroupSummary])
def list_groups(db: Database) -> list[ArticleGroup]:
    return list(db.scalars(select(ArticleGroup).order_by(ArticleGroup.id)))


@router.post("/groups", response_model=GroupSummary, status_code=status.HTTP_201_CREATED)
def create_group(data: GroupCreate, db: Database) -> ArticleGroup:
    group = ArticleGroup(name=data.name)
    db.add(group)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, detail="group_already_exists") from error
    return group


@router.get("", response_model=ArticlePage)
def list_articles(
    db: Database,
    q: str = Query("", max_length=120),
    topic: Topic | None = None,
    bookmarked: bool = False,
    origin: Origin | None = None,
    difficulty: Difficulty | None = None,
    duration: Duration | None = None,
    group_id: int | None = Query(None, ge=0, le=2_147_483_647),
    limit: int = Query(8, ge=1, le=24),
    offset: int = Query(0, ge=0, le=2_147_483_647),
) -> ArticlePage:
    rows = articles.list_articles(
        db, query=q.strip(), topic=topic, bookmarked=bookmarked, limit=limit + 1, offset=offset,
        origin=origin, difficulty=difficulty, duration=duration, group_id=group_id,
    )
    return ArticlePage(
        items=[ArticleSummary.model_validate(article) for article in rows[:limit]],
        has_more=len(rows) > limit,
    )


@router.post("", response_model=ArticleDetail, status_code=status.HTTP_201_CREATED)
def import_article(data: ArticleImport, db: Database) -> Article:
    article = prepare_article(data)
    db.add(article)
    db.flush()
    reading_integration.index_article_sentences(
        db, article_id=article.uid, sentences=reading_sentences(article)
    )
    db.commit()
    return article


def load_article(db: Session, article_id: int) -> Article:
    article = db.get(Article, article_id)
    if article is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="article_not_found")
    return article


@router.get("/{article_id}", response_model=ArticleDetail)
def read_article(article_id: ArticleID, db: Database) -> Article:
    article = load_article(db, article_id)
    if not reading_integration.has_annotations(db, article_id=article.uid):
        sentences = reading_sentences(article)
        reading_integration.index_article_sentences(db, article_id=article.uid, sentences=sentences)
        reading_integration.annotate_article_sentences(db, article_id=article.uid, sentences=sentences)
        db.commit()
    return article


@router.get("/{article_id}/marks", response_model=ArticleMarksOut)
def article_marks(article_id: ArticleID, db: Database) -> ArticleMarksOut:
    """Return every known word sense of an article, placed inside its paragraph.

    The reader needs paragraph offsets to render fading in place; sentence
    offsets are translated here, in the module that owns paragraphs.
    """
    article = load_article(db, article_id)
    marks = reading_marks.marks_for_article(db, article=article, user_id=LOCAL_USER_ID)
    counts = reading_marks.level_counts(marks)
    return ArticleMarksOut(
        article_id=article.uid,
        marks=[
            ParagraphMarkOut(
                word_sense_id=mark.word_sense_id,
                sense_key=mark.sense_key,
                lemma=mark.lemma,
                surface=mark.surface,
                paragraph_index=mark.paragraph_index,
                start=mark.start,
                end=mark.end,
                level=mark.level,
                level_label=tidefade.LEVEL_LABELS[mark.level],
                hint=mark.hint,
                kept=mark.kept,
            )
            for mark in marks
        ],
        level_counts={str(level): count for level, count in counts.items()},
    )


@router.put("/{article_id}/group", response_model=ArticleSummary)
def move_to_group(article_id: ArticleID, change: GroupChange, db: Database) -> Article:
    article = load_article(db, article_id)
    if article.origin != Origin.IMPORTED.value:
        raise HTTPException(422, detail="imported_articles_only")
    if change.group_id is not None and db.get(ArticleGroup, change.group_id) is None:
        raise HTTPException(404, detail="group_not_found")
    article.group_id = change.group_id
    db.commit()
    return article


def get_reading_state(db: Session, article_id: int) -> LocalReadingState:
    state = db.get(LocalReadingState, article_id)
    if state is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="article_not_found")
    return state


@router.put("/{article_id}/progress", response_model=ReadingState)
def update_progress(article_id: ArticleID, position: ReadingPosition, db: Database) -> LocalReadingState:
    state = get_reading_state(db, article_id)
    if not articles.has_paragraph(db, article_id, position.paragraph_index):
        raise HTTPException(422, detail="paragraph_not_found")
    state.paragraph_index = position.paragraph_index
    state.paragraph_offset = position.paragraph_offset
    state.fraction = position.fraction
    state.last_read_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return state


@router.put("/{article_id}/bookmark", response_model=ReadingState)
def update_bookmark(article_id: ArticleID, change: BookmarkChange, db: Database) -> LocalReadingState:
    state = get_reading_state(db, article_id)
    state.bookmarked = change.bookmarked
    db.commit()
    return state
