"""Reader annotations, saved sentences and the local glossary endpoint."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.article_access import visible_article
from app.api.dependencies import current_user_id
from app.api.errors import raise_api_error
from app.db.session import get_db
from app.models.annotations import Annotation, FavoriteSentence
from app.repositories import articles as article_repo
from app.schemas.annotations import (
    AnnotationIn,
    AnnotationOut,
    AnnotationPage,
    FavoriteSentenceIn,
    FavoriteSentenceOut,
    FavoriteSentencePage,
    TranslateIn,
    TranslateOut,
)
from app.services import annotations as service

router = APIRouter(prefix="/annotations", tags=["annotations"])
Database = Depends(get_db)


@router.get("/articles/{article_id}/dictionary", response_model=list[str])
def dictionary_words(
    article_id: int, db: Session = Database, user_id: int = Depends(current_user_id)
) -> list[str]:
    """Surfaces the reader may click because a local gloss is available."""
    article = visible_article(db, user_id=user_id, reference=article_id)
    return service.glossary_words([paragraph.text for paragraph in article.paragraphs])


@router.get("/articles/{article_id}", response_model=AnnotationPage)
def list_annotations(
    article_id: int, db: Session = Database, user_id: int = Depends(current_user_id)
) -> AnnotationPage:
    article = visible_article(db, user_id=user_id, reference=article_id)
    rows = db.scalars(
        select(Annotation).where(
            Annotation.user_id == user_id, Annotation.article_id == article.uid
        ).order_by(Annotation.created_at, Annotation.id)
    )
    return AnnotationPage(items=[AnnotationOut.model_validate(row) for row in rows])


@router.post(
    "/articles/{article_id}", response_model=AnnotationOut,
    status_code=status.HTTP_201_CREATED,
)
def save_annotation(
    article_id: int, payload: AnnotationIn, db: Session = Database,
    user_id: int = Depends(current_user_id),
) -> Annotation:
    article = visible_article(db, user_id=user_id, reference=article_id)
    if not article_repo.has_paragraph(db, article_id, payload.paragraph_index):
        raise_api_error(422, "paragraph_not_found", "段落不存在")
    if payload.end_offset <= payload.start_offset:
        raise_api_error(422, "annotation_range_invalid", "结束位置必须大于起始位置")
    sentence = service.sentence_id(
        article.uid, payload.paragraph_index, payload.sentence_index
    )
    row = db.scalars(
        select(Annotation).where(
            Annotation.user_id == user_id,
            Annotation.sentence_id == sentence,
            Annotation.start_offset == payload.start_offset,
            Annotation.end_offset == payload.end_offset,
            Annotation.kind == payload.kind,
        )
    ).first()
    if row is None:
        row = Annotation(
            user_id=user_id, article_id=article.uid, article_ref=article.id,
            paragraph_index=payload.paragraph_index, sentence_id=sentence,
            start_offset=payload.start_offset, end_offset=payload.end_offset,
            kind=payload.kind, note=payload.note,
        )
        db.add(row)
    else:
        row.note = payload.note
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{annotation_id}")
def remove_annotation(
    annotation_id: int, db: Session = Database, user_id: int = Depends(current_user_id)
) -> dict[str, bool]:
    row = db.get(Annotation, annotation_id)
    if row is None or row.user_id != user_id:
        raise_api_error(404, "annotation_not_found", "批注不存在")
    db.delete(row)
    db.commit()
    return {"removed": True}


@router.get("/sentences/articles/{article_id}", response_model=FavoriteSentencePage)
def list_favorites(
    article_id: int, db: Session = Database, user_id: int = Depends(current_user_id)
) -> FavoriteSentencePage:
    article = visible_article(db, user_id=user_id, reference=article_id)
    rows = db.scalars(
        select(FavoriteSentence).where(
            FavoriteSentence.user_id == user_id,
            FavoriteSentence.article_id == article.uid,
        ).order_by(FavoriteSentence.created_at, FavoriteSentence.id)
    )
    return FavoriteSentencePage(
        items=[FavoriteSentenceOut.model_validate(row) for row in rows]
    )


@router.post(
    "/sentences/articles/{article_id}", response_model=FavoriteSentenceOut,
    status_code=status.HTTP_201_CREATED,
)
def save_favorite(
    article_id: int, payload: FavoriteSentenceIn, db: Session = Database,
    user_id: int = Depends(current_user_id),
) -> FavoriteSentence:
    article = visible_article(db, user_id=user_id, reference=article_id)
    sentence = service.sentence_id(
        article.uid, payload.paragraph_index, payload.sentence_index
    )
    row = db.scalars(
        select(FavoriteSentence).where(
            FavoriteSentence.user_id == user_id, FavoriteSentence.sentence_id == sentence
        )
    ).first()
    if row is None:
        row = FavoriteSentence(
            user_id=user_id, article_id=article.uid, article_ref=article.id,
            paragraph_index=payload.paragraph_index, sentence_id=sentence,
            text=payload.text, translation=payload.translation,
        )
        db.add(row)
    else:
        row.text = payload.text
        if payload.translation is not None:
            row.translation = payload.translation
    db.commit()
    db.refresh(row)
    return row


@router.delete("/sentences/{favorite_id}")
def remove_favorite(
    favorite_id: int, db: Session = Database, user_id: int = Depends(current_user_id)
) -> dict[str, bool]:
    row = db.get(FavoriteSentence, favorite_id)
    if row is None or row.user_id != user_id:
        raise_api_error(404, "favorite_sentence_not_found", "收藏句不存在")
    db.delete(row)
    db.commit()
    return {"removed": True}


@router.post("/sentences/translate", response_model=TranslateOut)
def translate_sentence(payload: TranslateIn) -> TranslateOut:
    translation, note = service.translate_sentence(payload.sentence)
    return TranslateOut(translation=translation, note=note)
