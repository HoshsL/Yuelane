"""Vocabulary service: the learner's notebook, filtered and paged.

The notebook is not a list of words the learner has merely seen — it holds the
senses they deliberately kept. Reading a word in an article stores an
occurrence; only keeping it creates a review card, and only a card appears here.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.time import as_utc, utcnow
from app.models.learning import UserSenseMastery
from app.models.lexicon import Lexeme, WordSense
from app.models.review import ReviewCard
from app.services import review as review_service

SCOPE_ALL = "all"
SCOPE_LEARNING = "learning"
SCOPE_MASTERED = "mastered"
SCOPE_DUE = "due"
SCOPES = (SCOPE_ALL, SCOPE_LEARNING, SCOPE_MASTERED, SCOPE_DUE)

SORT_RECENT = "recent"
SORT_ALPHABETICAL = "alphabetical"
SORTS = (SORT_RECENT, SORT_ALPHABETICAL)

MASTERED_LEVEL = 3


class UnknownScopeError(ValueError):
    """The requested filter is not part of the notebook vocabulary."""


@dataclass(frozen=True)
class NotebookRow:
    """One notebook entry with everything the list needs to render it."""

    card: ReviewCard
    sense: WordSense
    lexeme: Lexeme
    mastery: UserSenseMastery | None


def entries(
    session: Session,
    *,
    user_id: int,
    scope: str = SCOPE_ALL,
    query: str = "",
    source: str = "",
    sort: str = SORT_RECENT,
    limit: int = 20,
    offset: int = 0,
    now: datetime | None = None,
) -> tuple[list[NotebookRow], int]:
    """Return one page of notebook entries plus the matching total."""
    if scope not in SCOPES:
        raise UnknownScopeError(scope)

    moment = now or utcnow()
    level = func.coalesce(UserSenseMastery.level, 0)
    conditions = [ReviewCard.user_id == user_id]
    if scope == SCOPE_DUE:
        conditions.append(ReviewCard.due_at <= moment)
    elif scope == SCOPE_MASTERED:
        conditions.append(level >= MASTERED_LEVEL)
    elif scope == SCOPE_LEARNING:
        conditions.append(level < MASTERED_LEVEL)

    source_title = source.strip()
    if source_title:
        conditions.append(ReviewCard.source_title == source_title)

    term = query.strip().lower()
    if term:
        pattern = f"%{term}%"
        conditions.append(
            func.lower(Lexeme.lemma).like(pattern)
            | func.lower(WordSense.definition_zh).like(pattern)
            | func.lower(func.coalesce(ReviewCard.context, "")).like(pattern)
            | func.lower(func.coalesce(ReviewCard.source_title, "")).like(pattern)
        )

    base = (
        select(ReviewCard, WordSense, Lexeme, UserSenseMastery)
        .join(WordSense, WordSense.id == ReviewCard.word_sense_id)
        .join(Lexeme, Lexeme.id == WordSense.lexeme_id)
        .outerjoin(
            UserSenseMastery,
            and_(
                UserSenseMastery.word_sense_id == ReviewCard.word_sense_id,
                UserSenseMastery.user_id == user_id,
            ),
        )
        .where(*conditions)
    )

    order = (
        Lexeme.lemma.asc()
        if sort == SORT_ALPHABETICAL
        else ReviewCard.created_at.desc()
    )
    rows = session.execute(base.order_by(order, ReviewCard.id.desc()).limit(limit).offset(offset)).all()
    total = session.scalar(
        select(func.count()).select_from(base.subquery())
    )
    return (
        [NotebookRow(card=card, sense=sense, lexeme=lexeme, mastery=mastery) for card, sense, lexeme, mastery in rows],
        int(total or 0),
    )


def sources(session: Session, *, user_id: int) -> list[str]:
    """Article titles that contributed at least one word."""
    values = session.scalars(
        select(ReviewCard.source_title)
        .where(ReviewCard.user_id == user_id, ReviewCard.source_title.is_not(None))
        .distinct()
        .order_by(ReviewCard.source_title)
    )
    return [value for value in values if value]


def counts(
    session: Session, *, user_id: int, now: datetime | None = None
) -> dict[str, int]:
    """Totals for the notebook header, independent of the current filters."""
    moment = now or utcnow()
    rows = session.execute(
        select(ReviewCard.due_at, UserSenseMastery.level)
        .outerjoin(
            UserSenseMastery,
            and_(
                UserSenseMastery.word_sense_id == ReviewCard.word_sense_id,
                UserSenseMastery.user_id == user_id,
            ),
        )
        .where(ReviewCard.user_id == user_id)
    ).all()
    mastered = sum(1 for _due, level in rows if (level or 0) >= MASTERED_LEVEL)
    return {
        "all": len(rows),
        "learning": len(rows) - mastered,
        "mastered": mastered,
        "due": sum(1 for due_at, _level in rows if as_utc(due_at) <= as_utc(moment)),
    }


def add(
    session: Session,
    *,
    user_id: int,
    sense: WordSense,
    article_id=None,
    article_ref: int | None = None,
    source_title: str | None = None,
    context: str | None = None,
) -> tuple[ReviewCard, bool]:
    """Keep a sense in the notebook. The second value reports a new card."""
    return review_service.ensure_card(
        session,
        user_id=user_id,
        sense=sense,
        article_id=article_id,
        article_ref=article_ref,
        source_title=source_title,
        context=context,
    )


def remove(session: Session, *, user_id: int, word_sense_id: int) -> bool:
    """Drop a card. Mastery stays: it is evidence, not notebook membership."""
    card = session.scalars(
        select(ReviewCard).where(
            ReviewCard.user_id == user_id,
            ReviewCard.word_sense_id == word_sense_id,
        )
    ).first()
    if card is None:
        return False
    session.delete(card)
    session.commit()
    return True
