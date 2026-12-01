"""FSRS-5 review scheduling.

The scheduler answers one question: given a card's memory state and the grade a
learner just gave, when should this card be shown again?

It implements the FSRS-5 formulas with the published default weights. The module
performs no I/O and holds no state; every function is a pure transformation, so
a schedule can be re-derived from the review log and tested in isolation.

Vocabulary:

``stability`` (S)  days until recall probability falls to 90%.
``difficulty`` (D) how hard this sense is for this learner, 1–10.
``retrievability`` (R) the modelled probability of recall right now.

A card starts as ``new``, moves through ``learning``, and settles in ``review``.
A failed review moves it to ``relearning`` and counts a lapse. Every decision
carries a human-readable reason so the interval can be explained.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.core.time import as_utc

RATING_AGAIN = 1
RATING_HARD = 2
RATING_GOOD = 3
RATING_EASY = 4
RATINGS = (RATING_AGAIN, RATING_HARD, RATING_GOOD, RATING_EASY)

STATE_NEW = "new"
STATE_LEARNING = "learning"
STATE_REVIEW = "review"
STATE_RELEARNING = "relearning"

RATING_LABELS = {
    RATING_AGAIN: "忘记",
    RATING_HARD: "勉强",
    RATING_GOOD: "记得",
    RATING_EASY: "轻松",
}

# FSRS-5 default weights (19 parameters).
DEFAULT_WEIGHTS: tuple[float, ...] = (
    0.40255,
    1.18385,
    3.173,
    15.69105,
    7.1949,
    0.5345,
    1.4604,
    0.0046,
    1.54575,
    0.1192,
    1.01925,
    1.9395,
    0.11,
    0.29605,
    2.2698,
    0.2315,
    2.9898,
    0.51655,
    0.6621,
)

DECAY = -0.5
FACTOR = 0.9 ** (1 / DECAY) - 1
MAX_INTERVAL_DAYS = 36500
RELEARN_DELAY = timedelta(minutes=10)
HARD_DELAY = timedelta(minutes=15)


class UnknownRatingError(ValueError):
    """The rating is outside the four-button scale."""


@dataclass(frozen=True)
class CardState:
    """The persisted memory state of one review card."""

    stability: float = 0.0
    difficulty: float = 0.0
    due_at: datetime | None = None
    last_review_at: datetime | None = None
    state: str = STATE_NEW
    review_count: int = 0
    lapse_count: int = 0
    scheduled_days: float = 0.0


@dataclass(frozen=True)
class ReviewOutcome:
    """The card after a review, plus the numbers the UI explains it with."""

    state: CardState
    interval_days: float
    elapsed_days: float
    retrievability: float | None
    reason: str


def retrievability(elapsed_days: float, stability: float) -> float:
    """Probability that the sense is still recalled after ``elapsed_days``."""
    if stability <= 0:
        return 0.0
    return (1 + FACTOR * max(elapsed_days, 0.0) / stability) ** DECAY


def initial_stability(rating: int, weights: tuple[float, ...] = DEFAULT_WEIGHTS) -> float:
    _check(rating)
    return weights[rating - 1]


def initial_difficulty(rating: int, weights: tuple[float, ...] = DEFAULT_WEIGHTS) -> float:
    _check(rating)
    return _clamp(weights[4] - _exp(weights[5] * (rating - 1)) + 1, 1.0, 10.0)


def next_difficulty(
    difficulty: float, rating: int, weights: tuple[float, ...] = DEFAULT_WEIGHTS
) -> float:
    """Difficulty after a review, damped so it cannot run away."""
    _check(rating)
    delta = -weights[6] * (rating - 3)
    damped = delta * (10 - difficulty) / 9
    reverted = weights[7] * initial_difficulty(RATING_EASY, weights) + (1 - weights[7]) * (
        difficulty + damped
    )
    return _clamp(reverted, 1.0, 10.0)


def next_recall_stability(
    difficulty: float,
    stability: float,
    retrievability_now: float,
    rating: int,
    weights: tuple[float, ...] = DEFAULT_WEIGHTS,
) -> float:
    """Stability after a successful review."""
    _check(rating)
    hard_penalty = weights[15] if rating == RATING_HARD else 1.0
    easy_bonus = weights[16] if rating == RATING_EASY else 1.0
    growth = (
        _exp(weights[8])
        * (11 - difficulty)
        * stability ** (-weights[9])
        * (_exp((1 - retrievability_now) * weights[10]) - 1)
        * hard_penalty
        * easy_bonus
    )
    return stability * (1 + growth)


def next_forget_stability(
    difficulty: float,
    stability: float,
    retrievability_now: float,
    weights: tuple[float, ...] = DEFAULT_WEIGHTS,
) -> float:
    """Stability after a lapse; never greater than it was before."""
    forgotten = (
        weights[11]
        * difficulty ** (-weights[12])
        * ((stability + 1) ** weights[13] - 1)
        * _exp((1 - retrievability_now) * weights[14])
    )
    return min(forgotten, stability)


def short_term_stability(
    stability: float, rating: int, weights: tuple[float, ...] = DEFAULT_WEIGHTS
) -> float:
    """Stability after a same-session review, where the curve has not moved."""
    _check(rating)
    return stability * _exp(weights[17] * (rating - 3 + weights[18]))


def next_interval_days(stability: float) -> int:
    """Days until the card is due again at the target retention."""
    return int(_clamp(float(_round_half_up(stability)), 1.0, float(MAX_INTERVAL_DAYS)))


def is_due(card: CardState, now: datetime) -> bool:
    return card.due_at is None or card.due_at <= now


def review(
    card: CardState,
    rating: int,
    *,
    now: datetime,
    weights: tuple[float, ...] = DEFAULT_WEIGHTS,
) -> ReviewOutcome:
    """Apply one review and return the card's next state."""
    _check(rating)
    if card.state == STATE_NEW:
        outcome = _first_review(card, rating, now=now, weights=weights)
    elif card.state in (STATE_LEARNING, STATE_RELEARNING):
        outcome = _repeat_review(card, rating, now=now, weights=weights)
    else:
        outcome = _scheduled_review(card, rating, now=now, weights=weights)
    return outcome


def _first_review(
    card: CardState, rating: int, *, now: datetime, weights: tuple[float, ...]
) -> ReviewOutcome:
    stability = initial_stability(rating, weights)
    difficulty = initial_difficulty(rating, weights)
    elapsed = 0.0
    if rating == RATING_AGAIN:
        return _outcome(
            card,
            stability,
            difficulty,
            state=STATE_LEARNING,
            delay=RELEARN_DELAY,
            now=now,
            elapsed=elapsed,
            reason=f"新词首次评分为{RATING_LABELS[rating]}，{_minutes(RELEARN_DELAY)} 后重看",
        )
    if rating == RATING_HARD:
        return _outcome(
            card,
            stability,
            difficulty,
            state=STATE_LEARNING,
            delay=HARD_DELAY,
            now=now,
            elapsed=elapsed,
            reason=f"新词首次评分为{RATING_LABELS[rating]}，{_minutes(HARD_DELAY)} 后再练一次",
        )
    days = next_interval_days(stability)
    return _outcome(
        card,
        stability,
        difficulty,
        state=STATE_REVIEW,
        delay=timedelta(days=days),
        now=now,
        elapsed=elapsed,
        reason=f"新词首次评分为{RATING_LABELS[rating]}，稳定性 {stability:.2f} 天，{days} 天后复习",
    )


def _repeat_review(
    card: CardState, rating: int, *, now: datetime, weights: tuple[float, ...]
) -> ReviewOutcome:
    elapsed = _elapsed_days(card, now)
    stability = short_term_stability(max(card.stability, 0.1), rating, weights)
    difficulty = next_difficulty(max(card.difficulty, 1.0), rating, weights)
    if rating <= RATING_HARD:
        delay = RELEARN_DELAY if rating == RATING_AGAIN else HARD_DELAY
        return _outcome(
            card,
            stability,
            difficulty,
            state=STATE_RELEARNING if rating == RATING_AGAIN else card.state,
            delay=delay,
            now=now,
            elapsed=elapsed,
            reason=(
                f"{RATING_LABELS[rating]}：仍在学习阶段，"
                f"{_minutes(delay)} 后重看（稳定性 {stability:.2f} 天）"
            ),
        )
    days = next_interval_days(stability)
    return _outcome(
        card,
        stability,
        difficulty,
        state=STATE_REVIEW,
        delay=timedelta(days=days),
        now=now,
        elapsed=elapsed,
        reason=(
            f"{RATING_LABELS[rating]}：结束学习阶段，"
            f"稳定性 {stability:.2f} 天，{days} 天后复习"
        ),
    )


def _scheduled_review(
    card: CardState, rating: int, *, now: datetime, weights: tuple[float, ...]
) -> ReviewOutcome:
    elapsed = _elapsed_days(card, now)
    recall = retrievability(elapsed, card.stability)
    difficulty = next_difficulty(max(card.difficulty, 1.0), rating, weights)
    if rating == RATING_AGAIN:
        stability = next_forget_stability(max(card.difficulty, 1.0), card.stability, recall, weights)
        return _outcome(
            card,
            stability,
            difficulty,
            state=STATE_RELEARNING,
            delay=RELEARN_DELAY,
            now=now,
            elapsed=elapsed,
            lapse=True,
            reason=(
                f"忘记：回顾概率 {recall:.2f}，稳定性 {card.stability:.2f} → "
                f"{stability:.2f} 天，{_minutes(RELEARN_DELAY)} 后重看"
            ),
        )
    stability = next_recall_stability(
        max(card.difficulty, 1.0), card.stability, recall, rating, weights
    )
    days = next_interval_days(stability)
    return _outcome(
        card,
        stability,
        difficulty,
        state=STATE_REVIEW,
        delay=timedelta(days=days),
        now=now,
        elapsed=elapsed,
        reason=(
            f"{RATING_LABELS[rating]}：回顾概率 {recall:.2f}，"
            f"稳定性 {card.stability:.2f} → {stability:.2f} 天，{days} 天后复习"
        ),
    )


def _outcome(
    card: CardState,
    stability: float,
    difficulty: float,
    *,
    state: str,
    delay: timedelta,
    now: datetime,
    elapsed: float,
    reason: str,
    lapse: bool = False,
) -> ReviewOutcome:
    interval = delay.total_seconds() / 86400
    return ReviewOutcome(
        state=replace(
            card,
            stability=round(stability, 4),
            difficulty=round(difficulty, 4),
            due_at=now + delay,
            last_review_at=now,
            state=state,
            review_count=card.review_count + 1,
            lapse_count=card.lapse_count + (1 if lapse else 0),
            scheduled_days=round(interval, 4),
        ),
        interval_days=round(interval, 4),
        elapsed_days=round(elapsed, 4),
        retrievability=round(retrievability(elapsed, card.stability), 4) if card.stability else None,
        reason=reason,
    )


def _elapsed_days(card: CardState, now: datetime) -> float:
    if card.last_review_at is None:
        return 0.0
    delta = as_utc(now) - as_utc(card.last_review_at)
    return max(delta.total_seconds() / 86400, 0.0)


def _check(rating: int) -> None:
    if rating not in RATINGS:
        raise UnknownRatingError(rating)


def _minutes(delay: timedelta) -> str:
    return f"{int(delay.total_seconds() // 60)} 分钟"


def _exp(value: float) -> float:
    return 2.718281828459045 ** min(value, 50.0)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _round_half_up(value: float) -> int:
    return int(value + 0.5) if value >= 0 else -int(-value + 0.5)
