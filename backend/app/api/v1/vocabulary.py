"""Notebook endpoints: keep a sense, list the notebook, drop a word."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.api.article_access import require_hosted_article
from app.api.dependencies import current_user_id
from app.core.time import utcnow
from app.db.session import get_db
from app.models.lexicon import WordSense
from app.models.review import ReviewCard
from app.providers.dictionary import get_dictionary_provider
from app.schemas.vocabulary import (
    VocabularyCounts,
    VocabularyCreate,
    VocabularyNoteIn,
    VocabularyPage,
    VocabularyRemoved,
    VocabularyWordOut,
)
from app.services import lexicon as lexicon_service
from app.services import mastery as mastery_service
from app.services import vocabulary as vocabulary_service

router = APIRouter(prefix="/vocabulary", tags=["vocabulary"])


@router.get("", response_model=VocabularyPage)
def list_notebook(
    session: Session = Depends(get_db),
    scope: str = Query("all"),
    q: str = Query("", max_length=120),
    source: str = Query("", max_length=180),
    sort: str = Query("recent"),
    limit: int = Query(20, ge=1, le=60),
    offset: int = Query(0, ge=0, le=200_000),
    user_id: int = Depends(current_user_id),
) -> VocabularyPage:
    """Return one page of kept words, filtered by assistance level."""
    if scope not in vocabulary_service.SCOPES:
        raise_api_error(422, "scope_unknown", "未知的筛选条件")
    if sort not in vocabulary_service.SORTS:
        raise_api_error(422, "sort_unknown", "未知的排序方式")

    moment = utcnow()
    rows, total = vocabulary_service.entries(
        session,
        user_id=user_id,
        scope=scope,
        query=q,
        source=source,
        sort=sort,
        limit=limit,
        offset=offset,
        now=moment,
    )
    return VocabularyPage(
        items=[VocabularyWordOut.from_row(row, now=moment) for row in rows],
        total=total,
        counts=VocabularyCounts(**vocabulary_service.counts(session, user_id=user_id, now=moment)),
        sources=vocabulary_service.sources(session, user_id=user_id),
    )


@router.post("", response_model=VocabularyWordOut)
def keep_word(
    payload: VocabularyCreate, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> VocabularyWordOut:
    """Keep a sense in the notebook. Repeating the call is harmless."""
    for reference in (payload.article_ref, payload.article_id):
        if reference is not None:
            require_hosted_article(session, user_id=user_id, reference=reference)
    sense = _resolve_sense(session, payload, user_id=user_id)
    card, _created = vocabulary_service.add(
        session,
        user_id=user_id,
        sense=sense,
        article_id=payload.article_id,
        article_ref=payload.article_ref,
        source_title=payload.source_title,
        context=payload.context,
    )
    mastery = mastery_service.get_or_create_mastery(
        session, user_id=user_id, word_sense_id=sense.id
    )
    session.commit()
    row = vocabulary_service.NotebookRow(
        card=card, sense=sense, lexeme=sense.lexeme, mastery=mastery
    )
    return VocabularyWordOut.from_row(row, now=utcnow())


@router.patch("/{word_sense_id}/note", response_model=VocabularyWordOut)
def update_note(
    word_sense_id: int, payload: VocabularyNoteIn, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> VocabularyWordOut:
    """Save the learner's own note for a kept sense."""
    card = session.scalars(
        select(ReviewCard).where(
            ReviewCard.user_id == user_id, ReviewCard.word_sense_id == word_sense_id
        )
    ).first()
    if card is None:
        raise_api_error(404, "review_card_not_found", "生词条目不存在")
    card.note = payload.note
    session.commit()
    sense = session.get(WordSense, word_sense_id)
    mastery = mastery_service.get_or_create_mastery(
        session, user_id=user_id, word_sense_id=word_sense_id
    )
    row = vocabulary_service.NotebookRow(
        card=card, sense=sense, lexeme=sense.lexeme, mastery=mastery
    )
    return VocabularyWordOut.from_row(row, now=utcnow())


@router.delete("/{word_sense_id}", response_model=VocabularyRemoved)
def drop_word(
    word_sense_id: int, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> VocabularyRemoved:
    """Drop a card. The sense's mastery history is left untouched."""
    removed = vocabulary_service.remove(
        session, user_id=user_id, word_sense_id=word_sense_id
    )
    return VocabularyRemoved(removed=removed)


def _resolve_sense(session: Session, payload: VocabularyCreate, *, user_id: int) -> WordSense:
    if payload.word_sense_id is not None:
        try:
            return lexicon_service.sense_detail(session, payload.word_sense_id, user_id=user_id)
        except lexicon_service.SenseNotFoundError:
            raise_api_error(404, "word_sense_not_found", "词义不存在")

    if payload.sense_key:
        record = get_dictionary_provider().find(payload.sense_key)
        if record is None:
            raise_api_error(422, "sense_key_unknown", "词典中没有该词义标识")
        return lexicon_service.ensure_sense(session, record)

    return lexicon_service.ensure_user_sense(
        session,
        term=payload.term or "",
        definition=payload.definition or "",
        pos=payload.pos,
    )
