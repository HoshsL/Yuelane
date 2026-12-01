"""ContextEcho endpoints: indexing, candidates and re-encounter attempts."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.algorithms import tidefade
from app.api.errors import raise_api_error
from app.core.identity import LOCAL_USER_ID
from app.db.session import get_db
from app.schemas.echo import (
    EchoAttemptCreate,
    EchoAttemptOut,
    EchoCandidateOut,
    EchoCandidatesOut,
    SentenceIndexCreate,
    SentenceIndexResult,
)
from app.services import echo as echo_service
from app.services import mastery as mastery_service
from app.services.lexicon import SenseNotFoundError

router = APIRouter(tags=["echo"])


@router.post(
    "/echo/sentences",
    response_model=SentenceIndexResult,
    status_code=status.HTTP_201_CREATED,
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
) -> EchoCandidatesOut:
    """Return unfamiliar sentences that still use the requested sense."""
    try:
        results = echo_service.candidates(
            session,
            user_id=LOCAL_USER_ID,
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


@router.post("/echo/attempts", response_model=EchoAttemptOut)
def submit_attempt(
    payload: EchoAttemptCreate, session: Session = Depends(get_db)
) -> EchoAttemptOut:
    """Record the answer on a re-encountered sense and update mastery."""
    try:
        echo_service.mark_seen(
            session,
            user_id=LOCAL_USER_ID,
            sentence_ref=payload.sentence_ref,
            word_sense_id=payload.word_sense_id,
        )
        mastery, decision = mastery_service.apply_event(
            session,
            user_id=LOCAL_USER_ID,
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
