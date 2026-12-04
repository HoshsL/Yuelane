"""Local article library, bookmark and progress endpoints."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.article_access import visible_article
from app.core.config import get_settings
from app.api.dependencies import current_user_id, require_local_mode
from app.db.session import get_db
from app.algorithms import tidefade
from app.models.article import Article, ArticleGroup, LocalReadingState
from app.models.user import User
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
from app.services import reading_integration, reading_marks, recommendations
from app.services.articles import prepare_article, reading_sentences
from app.services import users as user_service
from app.services.article_feeds import refresh_feeds

router = APIRouter(prefix="/articles", tags=["articles"])
Database = Annotated[Session, Depends(get_db)]
ArticleID = Annotated[int, Path(gt=0, le=2_147_483_647)]


@router.get("/editorial", response_model=EditorialEdition)
def get_edition(db: Database, user_id: int = Depends(current_user_id)) -> EditorialEdition:
    rows = articles.editorial_articles(db)
    articles.attach_reading(db, user_id=user_id, articles=rows)
    items = [ArticleSummary.model_validate(article) for article in rows]
    return EditorialEdition(featured=items[0] if items else None, picks=items[1:])


@router.get("/discovery", response_model=DiscoveryReading)
def get_discovery(db: Database, user_id: int = Depends(current_user_id)) -> DiscoveryReading:
    user = db.get(User, user_id)
    recommendation = recommendations.next_reading(db, user=user)
    continuation = articles.last_unfinished(db, user_id=user_id)
    recommended = recommendation.article if recommendation else None
    found = [item for item in (recommended, continuation) if item is not None]
    articles.attach_reading(db, user_id=user_id, articles=found)
    return DiscoveryReading(
        recommended=ArticleSummary.model_validate(recommended) if recommended else None,
        continuation=ArticleSummary.model_validate(continuation) if continuation else None,
        recommendation_reason=recommendation.reason if recommendation else None,
        feeds_configured=not get_settings().auth_required and bool(user_service.effective_feeds(db, user=user)),
    )


@router.post("/online/refresh", response_model=FeedRefresh, dependencies=[Depends(require_local_mode)])
def refresh_online_articles(
    db: Database, user_id: int = Depends(current_user_id)
) -> FeedRefresh:
    feeds = user_service.effective_feeds(db, user=db.get(User, user_id))
    added, failed = refresh_feeds(db, feeds)
    return FeedRefresh(added=added, failed=failed)


@router.get("/groups", response_model=list[GroupSummary])
def list_groups(db: Database, user_id: int = Depends(current_user_id)) -> list[ArticleGroup]:
    return list(db.scalars(select(ArticleGroup).where(
        ArticleGroup.owner_id == articles.group_owner(user_id),
    ).order_by(ArticleGroup.id)))


@router.post("/groups", response_model=GroupSummary, status_code=status.HTTP_201_CREATED)
def create_group(data: GroupCreate, db: Database, user_id: int = Depends(current_user_id)) -> ArticleGroup:
    group = ArticleGroup(name=data.name, owner_id=articles.group_owner(user_id))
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
    archived: bool = False,
    limit: int = Query(8, ge=1, le=24),
    offset: int = Query(0, ge=0, le=2_147_483_647),
    user_id: int = Depends(current_user_id),
) -> ArticlePage:
    rows = articles.list_articles(
        db, user_id=user_id, query=q.strip(), topic=topic, bookmarked=bookmarked,
        limit=limit + 1, offset=offset, origin=origin, difficulty=difficulty,
        duration=duration, group_id=group_id, archived=archived,
    )
    page = rows[:limit]
    articles.attach_reading(db, user_id=user_id, articles=page)
    return ArticlePage(
        items=[ArticleSummary.model_validate(article) for article in page],
        has_more=len(rows) > limit,
    )


@router.post("", response_model=ArticleDetail, status_code=status.HTTP_201_CREATED)
def import_article(
    data: ArticleImport, db: Database, user_id: int = Depends(current_user_id)
) -> Article:
    article = prepare_article(data)
    if get_settings().auth_required:
        article.owner_id = user_id
    db.add(article)
    db.flush()
    reading_integration.index_article_sentences(
        db, article_id=article.uid, sentences=reading_sentences(article)
    )
    db.commit()
    articles.attach_reading(db, user_id=user_id, articles=[article])
    return article


@router.get("/{article_id}", response_model=ArticleDetail)
def read_article(
    article_id: ArticleID, db: Database, user_id: int = Depends(current_user_id)
) -> Article:
    article = visible_article(db, user_id=user_id, reference=article_id)
    articles.attach_reading(db, user_id=user_id, articles=[article])
    if not reading_integration.has_annotations(db, article_id=article.uid):
        sentences = reading_sentences(article)
        reading_integration.index_article_sentences(db, article_id=article.uid, sentences=sentences)
        reading_integration.annotate_article_sentences(db, article_id=article.uid, sentences=sentences)
        db.commit()
    return article


@router.get("/{article_id}/marks", response_model=ArticleMarksOut)
def article_marks(
    article_id: ArticleID, db: Database, user_id: int = Depends(current_user_id)
) -> ArticleMarksOut:
    """Return every known word sense of an article, placed inside its paragraph.

    The reader needs paragraph offsets to render fading in place; sentence
    offsets are translated here, in the module that owns paragraphs.
    """
    article = visible_article(db, user_id=user_id, reference=article_id)
    marks = reading_marks.marks_for_article(db, article=article, user_id=user_id)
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
                reason=mark.reason,
            )
            for mark in marks
        ],
        level_counts={str(level): count for level, count in counts.items()},
    )


@router.put("/{article_id}/group", response_model=ArticleSummary)
def move_to_group(
    article_id: ArticleID, change: GroupChange, db: Database,
    user_id: int = Depends(current_user_id),
) -> Article:
    article = visible_article(db, user_id=user_id, reference=article_id)
    if article.origin != Origin.IMPORTED.value:
        raise HTTPException(422, detail="imported_articles_only")
    if change.group_id is not None:
        group = db.get(ArticleGroup, change.group_id)
        if group is None or group.owner_id != articles.group_owner(user_id):
            raise HTTPException(404, detail="group_not_found")
    article.group_id = change.group_id
    db.commit()
    articles.attach_reading(db, user_id=user_id, articles=[article])
    return article


@router.post("/{article_id}/archive", response_model=ArticleSummary,
             dependencies=[Depends(require_local_mode)])
def archive_article(
    article_id: ArticleID, db: Database, user_id: int = Depends(current_user_id)
) -> Article:
    article = visible_article(db, user_id=user_id, reference=article_id)
    article.archived = not article.archived
    db.commit()
    articles.attach_reading(db, user_id=user_id, articles=[article])
    return article


@router.delete("/cleanup-read", dependencies=[Depends(require_local_mode)])
def cleanup_read_articles(
    db: Database, user_id: int = Depends(current_user_id)
) -> dict[str, int]:
    """Archive the current profile's finished articles, keeping learning data."""
    ids = db.scalars(
        select(LocalReadingState.article_id).where(
            LocalReadingState.user_id == user_id, LocalReadingState.fraction >= 1
        )
    ).all()
    changed = 0
    for article_id in ids:
        article = db.get(Article, article_id)
        if article is not None and not article.archived:
            article.archived = True
            changed += 1
    db.commit()
    return {"archived": changed}


@router.delete("/{article_id}", dependencies=[Depends(require_local_mode)])
def delete_article(
    article_id: ArticleID, db: Database, user_id: int = Depends(current_user_id)
) -> dict[str, bool]:
    """Hide an imported article; notes, mastery and cards are left intact."""
    article = visible_article(db, user_id=user_id, reference=article_id)
    if article.origin != Origin.IMPORTED.value:
        raise HTTPException(422, detail="imported_articles_only")
    article.deleted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return {"removed": True}


def get_reading_state(db: Session, article_id: int, user_id: int) -> LocalReadingState:
    visible_article(db, user_id=user_id, reference=article_id)
    return articles.ensure_reading_state(db, user_id=user_id, article_id=article_id)


@router.put("/{article_id}/progress", response_model=ReadingState)
def update_progress(
    article_id: ArticleID, position: ReadingPosition, db: Database,
    user_id: int = Depends(current_user_id),
) -> LocalReadingState:
    state = get_reading_state(db, article_id, user_id)
    if not articles.has_paragraph(db, article_id, position.paragraph_index):
        raise HTTPException(422, detail="paragraph_not_found")
    state.paragraph_index = position.paragraph_index
    state.paragraph_offset = position.paragraph_offset
    state.fraction = position.fraction
    state.last_read_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return state


@router.put("/{article_id}/bookmark", response_model=ReadingState)
def update_bookmark(
    article_id: ArticleID, change: BookmarkChange, db: Database,
    user_id: int = Depends(current_user_id),
) -> LocalReadingState:
    state = get_reading_state(db, article_id, user_id)
    state.bookmarked = change.bookmarked
    db.commit()
    return state
