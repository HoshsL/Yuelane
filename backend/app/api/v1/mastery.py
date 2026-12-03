"""TideFade endpoints: mastery events and current state."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.algorithms import tidefade
from app.api.errors import raise_api_error
from app.api.article_access import require_hosted_article
from app.api.dependencies import current_user_id
from app.db.session import get_db
from app.schemas.mastery import MasteryEventCreate, MasteryEventOut, MasteryOut
from app.services import mastery as mastery_service
from app.services.lexicon import SenseNotFoundError, sense_detail

router = APIRouter(tags=["mastery"])


@router.post("/mastery/events", response_model=MasteryEventOut)
def create_event(
    payload: MasteryEventCreate, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> MasteryEventOut:
    """Apply one learning event and return the resulting assistance level."""
    if payload.article_id is not None:
        require_hosted_article(session, user_id=user_id, reference=payload.article_id)
    try:
        sense_detail(session, payload.word_sense_id, user_id=user_id)
        mastery, decision = mastery_service.apply_event(
            session,
            user_id=user_id,
            word_sense_id=payload.word_sense_id,
            event_type=payload.event_type,
            value=payload.value,
            confidence=payload.confidence,
            article_id=payload.article_id,
        )
    except SenseNotFoundError:
        raise_api_error(404, "word_sense_not_found", "词义不存在")
    except mastery_service.ManualValueRequiredError:
        raise_api_error(422, "manual_value_required", "manual_override 必须提供目标掌握度 value")
    except mastery_service.UnknownEventError:
        raise_api_error(422, "event_type_unknown", "未知的掌握度事件类型")

    state = tidefade.state_label(mastery_service.current_state(mastery))
    return MasteryEventOut(
        word_sense_id=mastery.word_sense_id,
        mastery=round(mastery.mastery, 4),
        level=mastery.level,
        level_label=tidefade.LEVEL_LABELS[mastery.level],
        state=state,
        changed=decision.changed,
        reason=decision.reason,
    )


@router.get("/mastery/{word_sense_id}", response_model=MasteryOut)
def get_mastery(
    word_sense_id: int, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> MasteryOut:
    """Return the current state of one word sense for the local user."""
    try:
        sense_detail(session, word_sense_id, user_id=user_id)
    except SenseNotFoundError:
        raise_api_error(404, "word_sense_not_found", "词义不存在")

    row = mastery_service.get_or_create_mastery(
        session, user_id=user_id, word_sense_id=word_sense_id
    )
    session.commit()
    state = tidefade.state_label(mastery_service.current_state(row))
    return MasteryOut(
        word_sense_id=row.word_sense_id,
        mastery=round(row.mastery, 4),
        level=row.level,
        level_label=tidefade.LEVEL_LABELS[row.level],
        state=state,
        consecutive_up=row.consecutive_up,
        last_change_at=row.last_change_at,
    )
