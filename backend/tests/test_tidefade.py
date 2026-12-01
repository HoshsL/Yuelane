from datetime import datetime, timedelta, timezone

import pytest

from app.algorithms import tidefade

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def test_lookup_miss_lowers_mastery_without_changing_the_first_level() -> None:
    state = tidefade.TideFadeState(mastery=0.42, level=tidefade.LEVEL_FULL_GLOSS)

    decision = tidefade.apply_event(state, "lookup_miss", now=NOW)

    assert decision.state.mastery == pytest.approx(0.27)
    assert decision.state.level == tidefade.LEVEL_FULL_GLOSS
    assert decision.changed is False


def test_mastery_is_clamped_to_the_unit_interval() -> None:
    low = tidefade.apply_event(
        tidefade.TideFadeState(mastery=0.05), "review_fail", now=NOW
    )
    high = tidefade.apply_event(
        tidefade.TideFadeState(mastery=0.95, level=tidefade.LEVEL_MARK),
        "transfer_correct",
        now=NOW,
    )

    assert low.state.mastery == 0.0
    assert high.state.mastery == 1.0


def test_raising_a_level_requires_two_consecutive_observations() -> None:
    state = tidefade.TideFadeState(mastery=0.62, level=tidefade.LEVEL_HINT)

    first = tidefade.apply_event(state, "transfer_correct", now=NOW)
    second = tidefade.apply_event(first.state, "transfer_correct", now=NOW)

    assert first.state.level == tidefade.LEVEL_HINT
    assert first.state.consecutive_up == 1
    assert second.state.level == tidefade.LEVEL_MARK
    assert second.changed is True
    assert "辅助等级由 L1 变为 L2" in second.reason


def test_a_downturn_resets_the_upward_streak() -> None:
    state = tidefade.TideFadeState(mastery=0.62, level=tidefade.LEVEL_HINT)
    first = tidefade.apply_event(state, "transfer_correct", now=NOW)

    dip = tidefade.apply_event(first.state, "lookup_miss", now=NOW)

    assert dip.state.consecutive_up == 0


def test_cooldown_blocks_a_downgrade_right_after_a_change() -> None:
    state = tidefade.TideFadeState(
        mastery=0.60, level=tidefade.LEVEL_MARK, last_change_at=NOW
    )

    decision = tidefade.apply_event(state, "review_fail", now=NOW + timedelta(hours=1))

    assert decision.state.level == tidefade.LEVEL_MARK
    assert decision.changed is False
    assert "24 小时" in decision.reason


def test_a_downgrade_happens_once_the_cooldown_has_passed() -> None:
    state = tidefade.TideFadeState(
        mastery=0.60, level=tidefade.LEVEL_MARK, last_change_at=NOW
    )

    decision = tidefade.apply_event(state, "review_fail", now=NOW + timedelta(hours=25))

    assert decision.state.level == tidefade.LEVEL_HINT
    assert decision.changed is True


def test_hysteresis_prevents_flicker_at_a_threshold() -> None:
    # 0.62 is above the 0.60 threshold, but not above threshold + hysteresis.
    state = tidefade.TideFadeState(mastery=0.57, level=tidefade.LEVEL_HINT)

    decision = tidefade.apply_event(state, "lookup_hit", now=NOW)

    assert decision.state.mastery == pytest.approx(0.59)
    assert decision.state.level == tidefade.LEVEL_HINT
    assert decision.state.consecutive_up == 1


def test_low_confidence_evidence_leaves_the_state_untouched() -> None:
    state = tidefade.TideFadeState(mastery=0.5, level=tidefade.LEVEL_FULL_GLOSS)

    decision = tidefade.apply_event(state, "lookup_miss", now=NOW, confidence=0.2)

    assert decision.state == state
    assert decision.changed is False
    assert "置信度" in decision.reason


def test_manual_override_applies_immediately() -> None:
    state = tidefade.TideFadeState(mastery=0.10, level=tidefade.LEVEL_FULL_GLOSS)

    decision = tidefade.apply_event(state, "manual_override", now=NOW, value=0.92)

    assert decision.state.level == tidefade.LEVEL_NONE
    assert decision.changed is True


def test_unknown_event_is_rejected() -> None:
    with pytest.raises(tidefade.UnknownEventError):
        tidefade.apply_event(tidefade.TideFadeState(), "teleport", now=NOW)


def test_level_for_maps_mastery_onto_levels() -> None:
    assert tidefade.level_for(0.0) == tidefade.LEVEL_FULL_GLOSS
    assert tidefade.level_for(0.35) == tidefade.LEVEL_HINT
    assert tidefade.level_for(0.62) == tidefade.LEVEL_MARK
    assert tidefade.level_for(0.99) == tidefade.LEVEL_NONE
