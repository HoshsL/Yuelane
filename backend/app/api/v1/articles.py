"""Local article library, bookmark and progress endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.article import Article, LocalReadingState
from app.repositories import articles
from app.schemas.article import (
    ArticleDetail,
    ArticleImport,
    ArticlePage,
    ArticleSummary,
    BookmarkChange,
    EditorialEdition,
    ReadingPosition,
    ReadingState,
    Topic,
)
from app.services.articles import prepare_article

router = APIRouter(prefix="/articles", tags=["articles"])
Database = Annotated[Session, Depends(get_db)]
ArticleID = Annotated[int, Path(gt=0, le=2_147_483_647)]


@router.get("/editorial", response_model=EditorialEdition)
def get_edition(db: Database) -> EditorialEdition:
    items = [ArticleSummary.model_validate(article) for article in articles.editorial_articles(db)]
    return EditorialEdition(featured=items[0] if items else None, picks=items[1:])


@router.get("", response_model=ArticlePage)
def list_articles(
    db: Database,
    q: str = Query("", max_length=120),
    topic: Topic | None = None,
    bookmarked: bool = False,
    limit: int = Query(8, ge=1, le=24),
    offset: int = Query(0, ge=0, le=2_147_483_647),
) -> ArticlePage:
    rows = articles.list_articles(
        db, query=q.strip(), topic=topic, bookmarked=bookmarked, limit=limit + 1, offset=offset
    )
    return ArticlePage(
        items=[ArticleSummary.model_validate(article) for article in rows[:limit]],
        has_more=len(rows) > limit,
    )


@router.post("", response_model=ArticleDetail, status_code=status.HTTP_201_CREATED)
def import_article(data: ArticleImport, db: Database) -> Article:
    article = prepare_article(data)
    db.add(article)
    db.commit()
    return article


@router.get("/{article_id}", response_model=ArticleDetail)
def read_article(article_id: ArticleID, db: Database) -> Article:
    article = db.get(Article, article_id)
    if article is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="article_not_found")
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
    db.commit()
    return state


@router.put("/{article_id}/bookmark", response_model=ReadingState)
def update_bookmark(article_id: ArticleID, change: BookmarkChange, db: Database) -> LocalReadingState:
    state = get_reading_state(db, article_id)
    state.bookmarked = change.bookmarked
    db.commit()
    return state
