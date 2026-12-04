"""Review service: keep cards, schedule them and record each grade.

A grade has two consequences that must stay in step:

* the card's FSRS state moves, which decides when the word returns;
* the sense's TideFade mastery moves, which decides how much help the reader
  still shows.

Both are applied in one transaction so a word can never be "remembered" for
scheduling while still marked as needing full glosses.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.algorithms import fsrs, tidefade
from app.core.time import as_utc, utcnow
from app.models.lexicon import Lexeme, WordSense
from app.models.review import ReviewCard, ReviewLog
from app.services import mastery as mastery_service


class CardNotFoundError(LookupError):
    """The review card does not exist for this learner."""


@dataclass(frozen=True)
class GradeResult:
    """What one grade changed, for the response and the review log."""

    card: ReviewCard
    outcome: fsrs.ReviewOutcome
    mastery: float
    level: int
    level_label: str
    level_changed: bool
    level_reason: str


def ensure_card(
    session: Session,
    *,
    user_id: int,
    sense: WordSense,
    article_id=None,
    article_ref: int | None = None,
    source_title: str | None = None,
    context: str | None = None,
) -> tuple[ReviewCard, bool]:
    """Return the learner's card for a sense, creating it on first sight."""
    existing = session.scalars(
        select(ReviewCard).where(
            ReviewCard.user_id == user_id,
            ReviewCard.word_sense_id == sense.id,
        )
    ).first()
    if existing is not None:
        if existing.context is None and context:
            existing.context = context
        if existing.source_title is None and source_title:
            existing.source_title = source_title
        if existing.article_ref is None and article_ref is not None:
            existing.article_ref = article_ref
        if existing.article_id is None and article_id is not None:
            existing.article_id = article_id
        mastery_service.get_or_create_mastery(
            session, user_id=user_id, word_sense_id=sense.id
        )
        session.commit()
        session.refresh(existing)
        return existing, False

    now = utcnow()
    card = ReviewCard(
        user_id=user_id,
        word_sense_id=sense.id,
        article_id=article_id,
        article_ref=article_ref,
        source_title=source_title,
        context=context,
        state=fsrs.STATE_NEW,
        due_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(card)
    mastery_service.get_or_create_mastery(session, user_id=user_id, word_sense_id=sense.id)
    session.commit()
    session.refresh(card)
    return card, True


def grade(
    session: Session,
    *,
    user_id: int,
    card_id: int,
    rating: int,
    now: datetime | None = None,
) -> GradeResult:
    """Apply one grade to a card and to the sense's assistance level."""
    card = session.get(ReviewCard, card_id)
    if card is None or card.user_id != user_id:
        raise CardNotFoundError(card_id)

    moment = now or utcnow()
    state_before = card.state
    outcome = fsrs.review(_state_of(card), rating, now=moment)
    next_state = outcome.state

    card.state = next_state.state
    card.stability = next_state.stability
    card.difficulty = next_state.difficulty
    card.due_at = next_state.due_at
    card.last_review_at = next_state.last_review_at
    card.review_count = next_state.review_count
    card.lapse_count = next_state.lapse_count
    card.scheduled_days = next_state.scheduled_days
    card.updated_at = moment

    session.add(
        ReviewLog(
            card_id=card.id,
            user_id=user_id,
            word_sense_id=card.word_sense_id,
            rating=rating,
            state_before=state_before,
            state_after=next_state.state,
            elapsed_days=outcome.elapsed_days,
            scheduled_days=outcome.interval_days,
            stability_after=next_state.stability,
            difficulty_after=next_state.difficulty,
            retrievability=outcome.retrievability,
            reason=outcome.reason,
            reviewed_at=moment,
        )
    )
    session.flush()

    event_type = "review_pass" if rating >= fsrs.RATING_GOOD else "review_fail"
    mastery_row, decision = mastery_service.apply_event(
        session,
        user_id=user_id,
        word_sense_id=card.word_sense_id,
        event_type=event_type,
        article_id=card.article_id,
        now=moment,
    )
    session.refresh(card)

    return GradeResult(
        card=card,
        outcome=outcome,
        mastery=mastery_row.mastery,
        level=mastery_row.level,
        level_label=tidefade.LEVEL_LABELS[mastery_row.level],
        level_changed=decision.changed,
        level_reason=decision.reason,
    )


def card_for(session: Session, *, user_id: int, card_id: int) -> ReviewCard:
    card = session.get(ReviewCard, card_id)
    if card is None or card.user_id != user_id:
        raise CardNotFoundError(card_id)
    return card


def set_suspended(
    session: Session, *, user_id: int, card_id: int, suspended: bool
) -> ReviewCard:
    """Pause or resume one card without losing its memory state."""
    card = card_for(session, user_id=user_id, card_id=card_id)
    card.suspended = suspended
    card.updated_at = utcnow()
    session.commit()
    session.refresh(card)
    return card


def defer(
    session: Session, *, user_id: int, card_id: int, days: int
) -> ReviewCard:
    """Move a card to a later day, keeping its FSRS state."""
    card = card_for(session, user_id=user_id, card_id=card_id)
    card.due_at = as_utc(card.due_at) + timedelta(days=days)
    card.updated_at = utcnow()
    session.commit()
    session.refresh(card)
    return card


def reset(
    session: Session, *, user_id: int, card_id: int
) -> ReviewCard:
    """Return a card to the new state and clear its grading history."""
    card = card_for(session, user_id=user_id, card_id=card_id)
    now = utcnow()
    card.state = fsrs.STATE_NEW
    card.stability = 0.0
    card.difficulty = 0.0
    card.due_at = now
    card.last_review_at = None
    card.review_count = 0
    card.lapse_count = 0
    card.scheduled_days = 0.0
    card.suspended = False
    card.updated_at = now
    session.query(ReviewLog).filter(
        ReviewLog.card_id == card.id, ReviewLog.user_id == user_id
    ).delete(synchronize_session=False)
    session.commit()
    session.refresh(card)
    return card


def create_card(
    session: Session,
    *,
    user_id: int,
    sense: WordSense,
    context: str | None = None,
    source_title: str | None = None,
) -> ReviewCard:
    """Start a card deliberately from the training page."""
    card, _created = ensure_card(
        session,
        user_id=user_id,
        sense=sense,
        context=context,
        source_title=source_title,
    )
    return card


def remove_card(session: Session, *, user_id: int, card_id: int) -> bool:
    card = card_for(session, user_id=user_id, card_id=card_id)
    session.delete(card)
    session.commit()
    return True


def due_cards(
    session: Session, *, user_id: int, now: datetime | None = None, limit: int = 40
) -> list[ReviewCard]:
    """Cards that are due, oldest due date first."""
    moment = now or utcnow()
    statement = (
        select(ReviewCard)
        .where(
            ReviewCard.user_id == user_id,
            ReviewCard.suspended.is_(False),
            ReviewCard.due_at <= moment,
        )
        .order_by(ReviewCard.due_at, ReviewCard.id)
        .limit(limit)
    )
    return list(session.scalars(statement))


def forecast(
    session: Session, *, user_id: int, days: int = 30, now: datetime | None = None
) -> list[int]:
    """How many cards fall due on each of the next ``days`` local days."""
    moment = now or utcnow()
    start = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = session.execute(
        select(ReviewCard.due_at).where(
            ReviewCard.user_id == user_id,
            ReviewCard.suspended.is_(False),
            ReviewCard.due_at < start + timedelta(days=days),
        )
    ).scalars()

    counts = [0] * days
    for due_at in rows:
        delta = (as_utc(due_at) - start).total_seconds() / 86400
        index = int(delta)
        if index < 0:
            index = 0
        if index < days:
            counts[index] += 1
    return counts


def totals(session: Session, *, user_id: int, now: datetime | None = None) -> tuple[int, int, int]:
    """Return total cards, cards due now, and cards reviewed in total."""
    moment = now or utcnow()
    total = session.scalar(
        select(func.count()).select_from(ReviewCard).where(ReviewCard.user_id == user_id)
    )
    due = session.scalar(
        select(func.count())
        .select_from(ReviewCard)
        .where(
            ReviewCard.user_id == user_id,
            ReviewCard.suspended.is_(False),
            ReviewCard.due_at <= moment,
        )
    )
    reviews = session.scalar(
        select(func.count()).select_from(ReviewLog).where(ReviewLog.user_id == user_id)
    )
    return int(total or 0), int(due or 0), int(reviews or 0)


def with_sense(session: Session, cards: list[ReviewCard]) -> dict[int, tuple[WordSense, Lexeme]]:
    """Load the sense and lexeme rows for a list of cards in one query."""
    ids = [card.word_sense_id for card in cards]
    if not ids:
        return {}
    rows = session.execute(
        select(WordSense, Lexeme)
        .join(Lexeme, Lexeme.id == WordSense.lexeme_id)
        .where(WordSense.id.in_(ids))
    ).all()
    return {sense.id: (sense, lexeme) for sense, lexeme in rows}


def _state_of(card: ReviewCard) -> fsrs.CardState:
    return fsrs.CardState(
        stability=card.stability,
        difficulty=card.difficulty,
        due_at=card.due_at,
        last_review_at=card.last_review_at,
        state=card.state,
        review_count=card.review_count,
        lapse_count=card.lapse_count,
        scheduled_days=card.scheduled_days,
    )


@dataclass(frozen=True)
class QueueItem:
    """A due card with the four interval previews the rating buttons show."""

    card: ReviewCard
    sense: WordSense
    lexeme: Lexeme
    intervals: list[str]


def preview_intervals(card: ReviewCard, *, now: datetime) -> list[str]:
    """Label each rating with the interval it would produce."""
    current = _state_of(card)
    labels: list[str] = []
    for rating in fsrs.RATINGS:
        outcome = fsrs.review(current, rating, now=now)
        labels.append(interval_label(outcome.interval_days))
    return labels


def interval_label(days: float) -> str:
    """Render an interval the way a learner reads it."""
    if days * 1440 < 60:
        return f"{max(1, round(days * 1440))} 分钟"
    if days < 1:
        return f"{round(days * 24)} 小时"
    if days < 30:
        return f"{round(days)} 天"
    if days < 365:
        return f"{days / 30:.1f} 个月"
    return f"{days / 365:.1f} 年"


def cards_with_sense(
    session: Session, *, user_id: int, now: datetime | None = None
) -> list[QueueItem]:
    """All of the learner's cards with their sense, newest first."""
    moment = now or utcnow()
    cards = list(session.scalars(
        select(ReviewCard)
        .where(ReviewCard.user_id == user_id)
        .order_by(ReviewCard.created_at.desc(), ReviewCard.id.desc())
    ))
    senses = with_sense(session, cards)
    return [
        QueueItem(
            card=card,
            sense=senses[card.word_sense_id][0],
            lexeme=senses[card.word_sense_id][1],
            intervals=preview_intervals(card, now=moment),
        )
        for card in cards if card.word_sense_id in senses
    ]


def queue(
    session: Session, *, user_id: int, now: datetime | None = None, limit: int = 40
) -> list[QueueItem]:
    """Due cards joined with their sense, ready for the session screen."""
    moment = now or utcnow()
    cards = due_cards(session, user_id=user_id, now=moment, limit=limit)
    senses = with_sense(session, cards)
    items: list[QueueItem] = []
    for card in cards:
        pair = senses.get(card.word_sense_id)
        if pair is None:
            continue
        sense, lexeme = pair
        items.append(
            QueueItem(
                card=card,
                sense=sense,
                lexeme=lexeme,
                intervals=preview_intervals(card, now=moment),
            )
        )
    return items
