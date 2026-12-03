"""Review endpoints: the due queue, a grade, and the coming workload."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.api.dependencies import current_user_id
from app.core.time import utcnow
from app.db.session import get_db
from app.schemas.review import (
    ReviewCardOut,
    ReviewForecastOut,
    ReviewGradeIn,
    ReviewGradeOut,
    ReviewQueueOut,
)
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
