"""ContextEcho endpoints: indexing, candidates and re-encounter attempts."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.algorithms import tidefade
from app.api.errors import raise_api_error
from app.api.dependencies import current_user_id, require_local_mode
from app.db.session import get_db
from app.schemas.echo import (
    EchoAttemptCreate,
    EchoAttemptOut,
    EchoBatchOut,
    EchoCandidateOut,
    EchoCandidatesOut,
    SentenceIndexCreate,
    SentenceIndexResult,
    SenseCandidatesOut,
)
from app.services import echo as echo_service
from app.services import mastery as mastery_service
from app.services.lexicon import SenseNotFoundError

router = APIRouter(tags=["echo"])


@router.post(
    "/echo/sentences",
    response_model=SentenceIndexResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_local_mode)],
)
def index_sentences(
    payload: SentenceIndexCreate, session: Session = Depends(get_db)
) -> SentenceIndexResult:
    """Add or refresh sentences in the echo index."""
    indexed = echo_service.index_sentences(
        session,
        [
            echo_service.IndexItem(
                article_id=item.article_id,
                sentence_id=item.sentence_id,
                text=item.text,
                difficulty_score=item.difficulty_score,
            )
            for item in payload.items
        ],
    )
    return SentenceIndexResult(indexed=indexed)


@router.get("/echo/candidates", response_model=EchoCandidatesOut)
def find_candidates(
    word_sense_id: int = Query(ge=1),
    limit: int = Query(default=5, ge=1, le=20),
    target_difficulty: float = Query(default=50.0, ge=0.0, le=100.0),
    session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> EchoCandidatesOut:
    """Return unfamiliar sentences that still use the requested sense."""
    try:
        results = echo_service.candidates(
            session,
            user_id=user_id,
            word_sense_id=word_sense_id,
            limit=limit,
            target_difficulty=target_difficulty,
        )
    except SenseNotFoundError:
        raise_api_error(404, "word_sense_not_found", "词义不存在")

    return EchoCandidatesOut(
        word_sense_id=word_sense_id,
        candidates=[
            EchoCandidateOut(
                sentence_ref=item.sentence_ref,
                article_id=item.article_id,
                sentence_id=item.sentence_id,
                text=item.text,
                difficulty_score=item.difficulty_score,
                confidence=item.confidence,
                score=item.score,
                reason=item.reason,
            )
            for item in results
        ],
    )


@router.get("/echo/candidates/batch", response_model=EchoBatchOut)
def find_candidates_batch(
    word_sense_ids: list[int] = Query(default=[]),
    limit: int = Query(default=3, ge=1, le=10),
    target_difficulty: float = Query(default=50.0, ge=0.0, le=100.0),
    session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> EchoBatchOut:
    """Return candidates for several due senses in one request."""
    if not word_sense_ids:
        raise_api_error(422, "word_sense_ids_missing", "至少需要一个 word_sense_id")
    if len(word_sense_ids) > 50:
        raise_api_error(422, "word_sense_ids_too_many", "一次最多查询 50 个义项")

    results, missing = echo_service.candidates_for_senses(
        session,
        user_id=user_id,
        word_sense_ids=word_sense_ids,
        limit=limit,
        target_difficulty=target_difficulty,
    )

    return EchoBatchOut(
        items=[
            SenseCandidatesOut(
                word_sense_id=sense_id,
                candidates=[
                    EchoCandidateOut(
                        sentence_ref=item.sentence_ref,
                        article_id=item.article_id,
                        sentence_id=item.sentence_id,
                        text=item.text,
                        difficulty_score=item.difficulty_score,
                        confidence=item.confidence,
                        score=item.score,
                        reason=item.reason,
                    )
                    for item in items
                ],
            )
            for sense_id, items in results
        ],
        requested=len(word_sense_ids),
        covered=sum(1 for _sense_id, items in results if items),
        missing=missing,
        note="只统计仍能提供陌生语境的义项；覆盖不足说明语料尚未收录该词义的新句子。",
    )


@router.post("/echo/attempts", response_model=EchoAttemptOut, dependencies=[Depends(require_local_mode)])
def submit_attempt(
    payload: EchoAttemptCreate, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> EchoAttemptOut:
    """Record the answer on a re-encountered sense and update mastery."""
    try:
        echo_service.mark_seen(
            session,
            user_id=user_id,
            sentence_ref=payload.sentence_ref,
            word_sense_id=payload.word_sense_id,
        )
        mastery, decision = mastery_service.apply_event(
            session,
            user_id=user_id,
            word_sense_id=payload.word_sense_id,
            event_type="transfer_correct" if payload.correct else "transfer_wrong",
        )
    except SenseNotFoundError:
        raise_api_error(404, "word_sense_not_found", "词义不存在")

    return EchoAttemptOut(
        word_sense_id=mastery.word_sense_id,
        correct=payload.correct,
        mastery=round(mastery.mastery, 4),
        level=mastery.level,
        level_label=tidefade.LEVEL_LABELS[mastery.level],
        state=tidefade.state_label(mastery_service.current_state(mastery)),
        reason=decision.reason,
    )
