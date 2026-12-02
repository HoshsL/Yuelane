"""TideMap: turn paragraph behaviour into a difficulty distribution.

Dwell time is only a proxy for difficulty, so the aggregation refuses the two
signals that most often mislead:

* segments far longer than a plausible reading pause are treated as the reader
  having left the page, and are excluded from dwell;
* segments shorter than a glance are not evidence of difficulty.

Every paragraph reports the components that produced its signal, so the reader
view can explain "this paragraph was hard" instead of asserting it.
"""

from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lexicon import Lexeme, WordSense
from app.models.tidemap import (
    EVENT_EXPLAIN,
    EVENT_LOOKUP,
    EVENT_PARAGRAPH_EXIT,
    EVENT_REPEAT_READ,
    ParagraphEvent,
)

MIN_DWELL_SECONDS = 2.0
MAX_DWELL_SECONDS = 300.0

LOOKUP_SATURATION = 4.0
EXPLAIN_SATURATION = 2.0
REPEAT_SATURATION = 2.0

WEIGHT_LOOKUP = 0.45
WEIGHT_EXPLAIN = 0.25
WEIGHT_REPEAT = 0.20
WEIGHT_DWELL = 0.10


class UnknownEventTypeError(ValueError):
    """The paragraph event type is not part of the TideMap vocabulary."""


@dataclass
class ParagraphAggregate:
    """Accumulated behaviour for one paragraph."""

    paragraph_index: int
    lookups: int = 0
    explain_requests: int = 0
    repeat_reads: int = 0
    dwell_seconds: float = 0.0
    excluded_dwells: int = 0
    senses: dict[int, int] = field(default_factory=dict)

    def add(self, event: ParagraphEvent) -> None:
        if event.event_type == EVENT_LOOKUP:
            self.lookups += 1
            if event.word_sense_id is not None:
                self.senses[event.word_sense_id] = self.senses.get(event.word_sense_id, 0) + 1
        elif event.event_type == EVENT_EXPLAIN:
            self.explain_requests += 1
        elif event.event_type == EVENT_REPEAT_READ:
            self.repeat_reads += 1
        elif event.event_type == EVENT_PARAGRAPH_EXIT and event.dwell_seconds is not None:
            if MIN_DWELL_SECONDS <= event.dwell_seconds <= MAX_DWELL_SECONDS:
                self.dwell_seconds += event.dwell_seconds
            else:
                self.excluded_dwells += 1


@dataclass(frozen=True)
class ParagraphSignal:
    """A paragraph's difficulty signal and the evidence behind it."""

    paragraph_index: int
    lookups: int
    explain_requests: int
    repeat_reads: int
    dwell_seconds: float
    excluded_dwells: int
    difficulty_signal: float
    evidence: dict[str, float]
    top_senses: list[dict]


def record_event(
    session: Session,
    *,
    user_id: int,
    article_id: UUID,
    paragraph_index: int,
    event_type: str,
    word_sense_id: int | None = None,
    dwell_seconds: float | None = None,
    client_ts=None,
) -> ParagraphEvent:
    """Store one paragraph-level signal."""
    event = ParagraphEvent(
        user_id=user_id,
        article_id=article_id,
        paragraph_index=paragraph_index,
        event_type=event_type,
        word_sense_id=word_sense_id,
        dwell_seconds=dwell_seconds,
        client_ts=client_ts,
    )
    session.add(event)
    session.commit()
    return event


def aggregate(session: Session, *, article_id: UUID, user_id: int) -> list[ParagraphSignal]:
    """Aggregate an article's paragraph behaviour into ranked signals."""
    events = session.scalars(
        select(ParagraphEvent)
        .where(ParagraphEvent.article_id == article_id, ParagraphEvent.user_id == user_id)
        .order_by(ParagraphEvent.id)
    ).all()

    buckets: dict[int, ParagraphAggregate] = {}
    for event in events:
        bucket = buckets.get(event.paragraph_index)
        if bucket is None:
            bucket = ParagraphAggregate(paragraph_index=event.paragraph_index)
            buckets[event.paragraph_index] = bucket
        bucket.add(event)

    if not buckets:
        return []

    dwell_values = [bucket.dwell_seconds for bucket in buckets.values() if bucket.dwell_seconds > 0]
    median_dwell = _median(dwell_values)
    senses = _sense_labels(session, {key for bucket in buckets.values() for key in bucket.senses})

    signals = [_signal(bucket, median_dwell, senses) for bucket in buckets.values()]
    return sorted(signals, key=lambda item: (-item.difficulty_signal, item.paragraph_index))


def _signal(
    bucket: ParagraphAggregate,
    median_dwell: float,
    senses: dict[int, tuple[str, str]],
) -> ParagraphSignal:
    lookup_part = min(bucket.lookups / LOOKUP_SATURATION, 1.0)
    explain_part = min(bucket.explain_requests / EXPLAIN_SATURATION, 1.0)
    repeat_part = min(bucket.repeat_reads / REPEAT_SATURATION, 1.0)
    if median_dwell > 0 and bucket.dwell_seconds > 0:
        dwell_part = min(bucket.dwell_seconds / (median_dwell * 3.0), 1.0)
    else:
        dwell_part = 0.0

    signal = (
        WEIGHT_LOOKUP * lookup_part
        + WEIGHT_EXPLAIN * explain_part
        + WEIGHT_REPEAT * repeat_part
        + WEIGHT_DWELL * dwell_part
    )

    top = sorted(bucket.senses.items(), key=lambda item: (-item[1], item[0]))[:3]
    top_senses = [
        {
            "word_sense_id": sense_id,
            "lemma": senses.get(sense_id, ("", ""))[0],
            "sense_key": senses.get(sense_id, ("", ""))[1],
            "count": count,
        }
        for sense_id, count in top
    ]

    return ParagraphSignal(
        paragraph_index=bucket.paragraph_index,
        lookups=bucket.lookups,
        explain_requests=bucket.explain_requests,
        repeat_reads=bucket.repeat_reads,
        dwell_seconds=round(bucket.dwell_seconds, 1),
        excluded_dwells=bucket.excluded_dwells,
        difficulty_signal=round(signal, 2),
        evidence={
            "lookup": round(lookup_part, 2),
            "explain": round(explain_part, 2),
            "repeat": round(repeat_part, 2),
            "dwell": round(dwell_part, 2),
        },
        top_senses=top_senses,
    )


def _sense_labels(
    session: Session, sense_ids: set[int]
) -> dict[int, tuple[str, str]]:
    if not sense_ids:
        return {}
    rows = session.execute(
        select(WordSense.id, WordSense.sense_key, Lexeme.lemma)
        .join(Lexeme, Lexeme.id == WordSense.lexeme_id)
        .where(WordSense.id.in_(sense_ids))
    ).all()
    return {sense_id: (lemma, sense_key) for sense_id, sense_key, lemma in rows}


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0
