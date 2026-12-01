"""FSRS scheduling behaviour."""

from datetime import datetime, timedelta, timezone

import pytest

from app.algorithms import fsrs

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def test_a_new_card_graded_good_enters_review_with_a_multi_day_interval() -> None:
    outcome = fsrs.review(fsrs.CardState(), fsrs.RATING_GOOD, now=NOW)

    assert outcome.state.state == fsrs.STATE_REVIEW
    assert outcome.interval_days >= 3
    assert outcome.state.due_at == NOW + timedelta(days=outcome.interval_days)
    assert outcome.state.review_count == 1


def test_a_forgotten_new_card_stays_in_learning_and_comes_back_in_minutes() -> None:
    outcome = fsrs.review(fsrs.CardState(), fsrs.RATING_AGAIN, now=NOW)

    assert outcome.state.state == fsrs.STATE_LEARNING
    assert outcome.state.due_at == NOW + timedelta(minutes=10)
    assert outcome.interval_days < 1
    assert outcome.state.lapse_count == 0


def test_retrievability_falls_as_time_passes() -> None:
    fresh = fsrs.retrievability(0, 10.0)
    week = fsrs.retrievability(7, 10.0)
    month = fsrs.retrievability(30, 10.0)

    assert fresh == pytest.approx(1.0)
    assert 0.0 < month < week < fresh


def test_failing_a_review_card_counts_a_lapse_and_lowers_stability() -> None:
    learned = fsrs.review(fsrs.CardState(), fsrs.RATING_GOOD, now=NOW).state
    later = NOW + timedelta(days=learned.scheduled_days)

    outcome = fsrs.review(learned, fsrs.RATING_AGAIN, now=later)

    assert outcome.state.state == fsrs.STATE_RELEARNING
    assert outcome.state.lapse_count == 1
    assert outcome.state.stability < learned.stability
    assert outcome.state.due_at == later + timedelta(minutes=10)


def test_successful_reviews_stretch_the_interval() -> None:
    card = fsrs.CardState()
    intervals: list[float] = []
    moment = NOW

    for _ in range(5):
        outcome = fsrs.review(card, fsrs.RATING_GOOD, now=moment)
        intervals.append(outcome.interval_days)
        card = outcome.state
        moment = card.due_at

    assert intervals == sorted(intervals)
    assert intervals[-1] > intervals[0]


def test_easy_is_scheduled_further_out_than_good() -> None:
    good = fsrs.review(fsrs.CardState(), fsrs.RATING_GOOD, now=NOW)
    easy = fsrs.review(fsrs.CardState(), fsrs.RATING_EASY, now=NOW)

    assert easy.interval_days > good.interval_days


def test_an_unknown_rating_is_rejected() -> None:
    with pytest.raises(fsrs.UnknownRatingError):
        fsrs.review(fsrs.CardState(), 5, now=NOW)


def test_a_new_card_is_due_immediately() -> None:
    assert fsrs.is_due(fsrs.CardState(), NOW) is True

    scheduled = fsrs.review(fsrs.CardState(), fsrs.RATING_GOOD, now=NOW).state
    assert fsrs.is_due(scheduled, NOW) is False
    assert fsrs.is_due(scheduled, scheduled.due_at) is True


def test_difficulty_stays_inside_the_documented_range() -> None:
    card = fsrs.CardState()
    moment = NOW

    for rating in (4, 1, 1, 4, 3):
        card = fsrs.review(card, rating, now=moment).state
        moment = card.due_at
        assert 1.0 <= card.difficulty <= 10.0
