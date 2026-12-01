"""TideFade: the assistance level state machine.

A user's mastery of one word sense moves within ``[0, 1]``. The assistance
level is derived from that mastery, but with two safeguards that keep the
reading experience stable:

* hysteresis — a level is only left once mastery clears its threshold by
  ``HYSTERESIS``, so values hovering at a boundary do not flicker;
* cooldown — a raise is not immediately undone by the next event.

Raising a level (towards less assistance) additionally requires
``REQUIRED_UP_OBSERVATIONS`` consecutive observations, because withdrawing help
too early is costlier than offering it a little longer. Lowering a level
(towards more assistance) is immediate.

The module performs no I/O. Every decision carries a human-readable reason so
that a level change can be explained in the reader and stored for review.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.core.time import as_utc

LEVEL_FULL_GLOSS = 0
LEVEL_HINT = 1
LEVEL_MARK = 2
LEVEL_NONE = 3

MIN_LEVEL = LEVEL_FULL_GLOSS
MAX_LEVEL = LEVEL_NONE

LEVEL_LABELS = {
    LEVEL_FULL_GLOSS: "完整释义",
    LEVEL_HINT: "简短提示",
    LEVEL_MARK: "轻量标记",
    LEVEL_NONE: "无辅助",
}

# Mastery needed to enter the next level, indexed by the current level.
UP_THRESHOLDS = (0.30, 0.60, 0.85)
HYSTERESIS = 0.05
COOLDOWN = timedelta(hours=24)
REQUIRED_UP_OBSERVATIONS = 2

MANUAL_EVENT = "manual_override"
MIN_EVIDENCE_CONFIDENCE = 0.5

EVENT_DELTAS = {
    "lookup_miss": -0.15,
    "lookup_hit": 0.02,
    "review_pass": 0.10,
    "review_fail": -0.20,
    "transfer_correct": 0.15,
    "transfer_wrong": -0.10,
}


class UnknownEventError(ValueError):
    """The event type is not part of the TideFade vocabulary."""


class ManualValueRequiredError(ValueError):
    """A manual override did not include the target mastery value."""


@dataclass(frozen=True)
class TideFadeState:
    """Persisted state for one user and word sense."""

    mastery: float = 0.0
    level: int = LEVEL_FULL_GLOSS
    consecutive_up: int = 0
    last_change_at: datetime | None = None

    def as_dict(self) -> dict:
        return {
            "mastery": round(self.mastery, 4),
            "level": self.level,
            "consecutive_up": self.consecutive_up,
        }


@dataclass(frozen=True)
class TideFadeDecision:
    """The state after an event, plus why it changed."""

    state: TideFadeState
    changed: bool
    reason: str


def level_for(mastery: float) -> int:
    """Return the level implied by ``mastery`` without hysteresis."""
    level = MIN_LEVEL
    for threshold in UP_THRESHOLDS:
        if mastery >= threshold:
            level += 1
        else:
            break
    return min(level, MAX_LEVEL)


def apply_event(
    state: TideFadeState,
    event_type: str,
    *,
    now: datetime,
    value: float | None = None,
    confidence: float = 1.0,
) -> TideFadeDecision:
    """Apply one learning event and return the resulting state.

    ``confidence`` expresses how certain the word sense itself is. An event
    below ``MIN_EVIDENCE_CONFIDENCE`` is recorded but does not move mastery:
    misidentifying a sense must not silently change a learner's level.
    """
    if event_type != MANUAL_EVENT and event_type not in EVENT_DELTAS:
        raise UnknownEventError(event_type)

    if confidence < MIN_EVIDENCE_CONFIDENCE:
        return TideFadeDecision(
            state=state,
            changed=False,
            reason=f"词义判定置信度 {confidence:.2f} 低于门槛，辅助等级未变",
        )

    if event_type == MANUAL_EVENT:
        return _apply_manual(state, value, now)

    delta = EVENT_DELTAS[event_type]
    mastery = _clamp(state.mastery + delta)
    return _settle(
        state,
        mastery,
        now=now,
        reason_prefix=f"{event_type} 使掌握度 {state.mastery:.2f} → {mastery:.2f}",
        allow_up=True,
        allow_down=True,
    )


def _apply_manual(state: TideFadeState, value: float | None, now: datetime) -> TideFadeDecision:
    if value is None:
        raise ManualValueRequiredError("manual_override 需要提供 value")
    mastery = _clamp(value)
    target = level_for(mastery)
    if target == state.level:
        return TideFadeDecision(
            state=replace(state, mastery=mastery),
            changed=False,
            reason=f"用户手动设置掌握度为 {mastery:.2f}，辅助等级仍为 L{state.level}",
        )
    return TideFadeDecision(
        state=TideFadeState(
            mastery=mastery,
            level=target,
            consecutive_up=0,
            last_change_at=now,
        ),
        changed=True,
        reason=(
            f"用户手动设置掌握度为 {mastery:.2f}，"
            f"辅助等级由 L{state.level} 变为 L{target}（{LEVEL_LABELS[target]}）"
        ),
    )


def _settle(
    state: TideFadeState,
    mastery: float,
    *,
    now: datetime,
    reason_prefix: str,
    allow_up: bool,
    allow_down: bool,
) -> TideFadeDecision:
    level = state.level
    consecutive_up = state.consecutive_up + 1 if mastery > state.mastery else 0

    if allow_up and level < MAX_LEVEL and mastery >= UP_THRESHOLDS[level] + HYSTERESIS:
        if consecutive_up < REQUIRED_UP_OBSERVATIONS:
            return TideFadeDecision(
                state=TideFadeState(mastery, level, consecutive_up, state.last_change_at),
                changed=False,
                reason=(
                    f"{reason_prefix}；接近 L{level + 1} 门槛，"
                    f"需连续 {REQUIRED_UP_OBSERVATIONS} 次达标（当前 {consecutive_up} 次）"
                ),
            )
        if _in_cooldown(state, now):
            return TideFadeDecision(
                state=TideFadeState(mastery, level, consecutive_up, state.last_change_at),
                changed=False,
                reason=f"{reason_prefix}；距上次变更不足 24 小时，暂不调整辅助等级",
            )
        return _raise_level(state, level + 1, mastery, now, reason_prefix)

    if allow_down and level > MIN_LEVEL and mastery <= UP_THRESHOLDS[level - 1] - HYSTERESIS:
        if _in_cooldown(state, now):
            return TideFadeDecision(
                state=TideFadeState(mastery, level, 0, state.last_change_at),
                changed=False,
                reason=f"{reason_prefix}；距上次变更不足 24 小时，暂不调整辅助等级",
            )
        return _raise_level(state, level - 1, mastery, now, reason_prefix)

    return TideFadeDecision(
        state=TideFadeState(mastery, level, consecutive_up, state.last_change_at),
        changed=False,
        reason=f"{reason_prefix}；辅助等级保持 L{level}",
    )


def _raise_level(
    state: TideFadeState, new_level: int, mastery: float, now: datetime, reason_prefix: str
) -> TideFadeDecision:
    direction = "升高" if new_level > state.level else "降低"
    return TideFadeDecision(
        state=TideFadeState(
            mastery=mastery,
            level=new_level,
            consecutive_up=0,
            last_change_at=now,
        ),
        changed=True,
        reason=(
            f"{reason_prefix}；辅助等级由 L{state.level} 变为 L{new_level}"
            f"（{LEVEL_LABELS[new_level]}，辅助{direction}）"
        ),
    )


def _in_cooldown(state: TideFadeState, now: datetime) -> bool:
    if state.last_change_at is None:
        return False
    return as_utc(now) - as_utc(state.last_change_at) < COOLDOWN


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def state_label(state: TideFadeState) -> str:
    """Map a state onto the vocabulary used by the vocabulary list."""
    if state.mastery <= 0.0 and state.last_change_at is None and state.level == MIN_LEVEL:
        return "new"
    if state.level >= LEVEL_NONE:
        return "mastered"
    if state.level >= LEVEL_MARK:
        return "reviewing"
    return "learning"
