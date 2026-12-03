"""TideFade service: apply mastery events and persist the resulting state."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms import tidefade
from app.core.time import utcnow
from app.models.learning import AssistanceRecord, SenseEventLog, UserSenseMastery
from app.models.lexicon import WordSense
from app.services.lexicon import SenseNotFoundError


class UnknownEventError(ValueError):
    """The event type is not part of the TideFade vocabulary."""


class ManualValueRequiredError(ValueError):
    """A manual override event is missing its target value."""


def get_or_create_mastery(session: Session, *, user_id: int, word_sense_id: int) -> UserSenseMastery:
    """Return the mastery row for a user and word sense, creating it if needed."""
    mastery = session.scalars(
        select(UserSenseMastery).where(
            UserSenseMastery.user_id == user_id,
            UserSenseMastery.word_sense_id == word_sense_id,
        )
    ).first()
    if mastery is not None:
        return mastery

    mastery = UserSenseMastery(user_id=user_id, word_sense_id=word_sense_id)
    session.add(mastery)
    session.flush()
    return mastery


def apply_event(
    session: Session,
    *,
    user_id: int,
    word_sense_id: int,
    event_type: str,
    value: float | None = None,
    confidence: float = 1.0,
    article_id: UUID | None = None,
    now: datetime | None = None,
    commit: bool = True,
) -> tuple[UserSenseMastery, tidefade.TideFadeDecision]:
    """Apply one event, persist the state and record any level change."""
    if session.get(WordSense, word_sense_id) is None:
        raise SenseNotFoundError(word_sense_id)

    moment = now or utcnow()
    mastery = get_or_create_mastery(session, user_id=user_id, word_sense_id=word_sense_id)
    previous_level = mastery.level

    state = tidefade.TideFadeState(
        mastery=mastery.mastery,
        level=mastery.level,
        consecutive_up=mastery.consecutive_up,
        last_change_at=mastery.last_change_at,
    )
    try:
        decision = tidefade.apply_event(
            state,
            event_type,
            now=moment,
            value=value,
            confidence=confidence,
        )
    except tidefade.ManualValueRequiredError as error:
        raise ManualValueRequiredError(str(error)) from error
    except tidefade.UnknownEventError as error:
        raise UnknownEventError(str(error)) from error

    mastery.mastery = decision.state.mastery
    mastery.level = decision.state.level
    mastery.consecutive_up = decision.state.consecutive_up
    mastery.last_change_at = decision.state.last_change_at
    mastery.updated_at = moment

    session.add(
        SenseEventLog(
            user_id=user_id,
            word_sense_id=word_sense_id,
            event_type=event_type,
            confidence=confidence,
            article_id=article_id,
            reason=decision.reason,
            created_at=moment,
        )
    )
    if decision.changed and decision.state.level != previous_level:
        session.add(
            AssistanceRecord(
                user_id=user_id,
                word_sense_id=word_sense_id,
                from_level=previous_level,
                to_level=decision.state.level,
                reason=decision.reason,
                evidence={
                    "event_type": event_type,
                    "mastery": round(decision.state.mastery, 4),
                    "confidence": confidence,
                },
                created_at=moment,
            )
        )

    if commit:
        session.commit()
        session.refresh(mastery)
    return mastery, decision


def current_state(mastery: UserSenseMastery) -> tidefade.TideFadeState:
    """Project the persisted row back onto the state machine value."""
    return tidefade.TideFadeState(
        mastery=mastery.mastery,
        level=mastery.level,
        consecutive_up=mastery.consecutive_up,
        last_change_at=mastery.last_change_at,
    )
