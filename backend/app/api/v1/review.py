"""Review endpoints: the due queue, a grade, and the coming workload."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.api.dependencies import current_user_id
from app.core.time import utcnow
from app.db.session import get_db
from app.providers.dictionary import get_dictionary_provider
from app.schemas.review import (
    ReviewActionOut,
    ReviewCardCreate,
    ReviewCardOut,
    ReviewDeferIn,
    ReviewForecastOut,
    ReviewGradeIn,
    ReviewGradeOut,
    ReviewQueueOut,
)
from app.services import lexicon as lexicon_service
from app.services import review as review_service

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/queue", response_model=ReviewQueueOut)
def due_queue(
    session: Session = Depends(get_db),
    limit: int = Query(40, ge=1, le=200),
    user_id: int = Depends(current_user_id),
) -> ReviewQueueOut:
    """Cards that are due now, oldest first, with interval previews."""
    moment = utcnow()
    items = review_service.queue(session, user_id=user_id, now=moment, limit=limit)
    total, due, _reviews = review_service.totals(session, user_id=user_id, now=moment)
    return ReviewQueueOut(
        items=[ReviewCardOut.from_item(item) for item in items],
        due_total=due,
        total_cards=total,
    )


@router.post("/{card_id}/grade", response_model=ReviewGradeOut)
def grade_card(
    card_id: int, payload: ReviewGradeIn, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ReviewGradeOut:
    """Grade one card and return the interval that follows from it."""
    try:
        result = review_service.grade(
            session, user_id=user_id, card_id=card_id, rating=payload.rating
        )
    except review_service.CardNotFoundError:
        raise_api_error(404, "review_card_not_found", "复习卡片不存在")
    return ReviewGradeOut(
        card_id=result.card.id,
        word_sense_id=result.card.word_sense_id,
        rating=payload.rating,
        interval_days=result.outcome.interval_days,
        due_at=result.card.due_at,
        state=result.card.state,
        reason=result.outcome.reason,
        mastery=round(result.mastery, 4),
        level=result.level,
        level_label=result.level_label,
        level_changed=result.level_changed,
        level_reason=result.level_reason,
    )


@router.get("/cards", response_model=list[ReviewCardOut])
def list_cards(
    session: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> list[ReviewCardOut]:
    """Every card, including paused ones, for management on the training page."""
    moment = utcnow()
    items = review_service.cards_with_sense(session, user_id=user_id, now=moment)
    return [ReviewCardOut.from_item(item) for item in items]


@router.post("/cards", response_model=ReviewCardOut, status_code=201)
def create_card(
    payload: ReviewCardCreate, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ReviewCardOut:
    """Create a review card by hand from the training page."""
    if payload.word_sense_id is not None:
        try:
            sense = lexicon_service.sense_detail(
                session, payload.word_sense_id, user_id=user_id
            )
        except lexicon_service.SenseNotFoundError:
            raise_api_error(404, "word_sense_not_found", "词义不存在")
    else:
        record = get_dictionary_provider().find(payload.sense_key or "")
        if record is None:
            raise_api_error(422, "sense_key_unknown", "词典中没有该词义标识")
        sense = lexicon_service.ensure_sense(session, record)
    card = review_service.create_card(
        session,
        user_id=user_id,
        sense=sense,
        context=payload.context,
        source_title=payload.source_title,
    )
    pair = (sense, sense.lexeme)
    return ReviewCardOut.from_item(
        review_service.QueueItem(
            card=card, sense=pair[0], lexeme=pair[1],
            intervals=review_service.preview_intervals(card, now=utcnow()),
        )
    )


def _action_out(card) -> ReviewActionOut:
    return ReviewActionOut(
        card_id=card.id, suspended=card.suspended,
        due_at=card.due_at, state=card.state,
    )


@router.post("/{card_id}/suspend", response_model=ReviewActionOut)
def suspend_card(
    card_id: int, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ReviewActionOut:
    try:
        card = review_service.set_suspended(
            session, user_id=user_id, card_id=card_id, suspended=True
        )
    except review_service.CardNotFoundError:
        raise_api_error(404, "review_card_not_found", "复习卡片不存在")
    return _action_out(card)


@router.post("/{card_id}/resume", response_model=ReviewActionOut)
def resume_card(
    card_id: int, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ReviewActionOut:
    try:
        card = review_service.set_suspended(
            session, user_id=user_id, card_id=card_id, suspended=False
        )
    except review_service.CardNotFoundError:
        raise_api_error(404, "review_card_not_found", "复习卡片不存在")
    return _action_out(card)


@router.post("/{card_id}/defer", response_model=ReviewActionOut)
def defer_card(
    card_id: int, payload: ReviewDeferIn, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ReviewActionOut:
    try:
        card = review_service.defer(
            session, user_id=user_id, card_id=card_id, days=payload.days
        )
    except review_service.CardNotFoundError:
        raise_api_error(404, "review_card_not_found", "复习卡片不存在")
    return _action_out(card)


@router.post("/{card_id}/reset", response_model=ReviewActionOut)
def reset_card(
    card_id: int, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ReviewActionOut:
    try:
        card = review_service.reset(session, user_id=user_id, card_id=card_id)
    except review_service.CardNotFoundError:
        raise_api_error(404, "review_card_not_found", "复习卡片不存在")
    return _action_out(card)


@router.delete("/{card_id}")
def delete_card(
    card_id: int, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> dict[str, bool]:
    try:
        removed = review_service.remove_card(
            session, user_id=user_id, card_id=card_id
        )
    except review_service.CardNotFoundError:
        raise_api_error(404, "review_card_not_found", "复习卡片不存在")
    return {"removed": removed}


@router.get("/forecast", response_model=ReviewForecastOut)
def coverage(
    session: Session = Depends(get_db), days: int = Query(30, ge=1, le=90),
    user_id: int = Depends(current_user_id),
) -> ReviewForecastOut:
    """How many cards fall due each day, starting today."""
    moment = utcnow()
    _total, due, _reviews = review_service.totals(session, user_id=user_id, now=moment)
    return ReviewForecastOut(
        days=review_service.forecast(session, user_id=user_id, days=days, now=moment),
        due_today=due,
    )
