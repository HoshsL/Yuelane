"""Insights service: turn stored activity into the study report.

Everything here is derived from rows the application already keeps — reading
seconds, review logs, cards and reading positions. Nothing is estimated: a day
with no activity is a day with zero minutes, and a metric that lacks evidence is
reported as zero rather than filled in with a plausible-looking number.

Calendar days are bucketed in the learner's local time. The client supplies its
offset because the server has no way to know it.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import as_utc, utcnow
from app.models.article import Article, LocalReadingState, Paragraph
from app.models.learning import SenseEventLog
from app.models.reading import ReadingSession
from app.models.review import ReviewCard, ReviewLog
from app.models.tidemap import ParagraphEvent
from app.models.user import User
from app.repositories.articles import article_scope
from app.schemas.user import StudyGoals

CALENDAR_DAYS = 182
RECENT_ARTICLES = 5
RETENTION_WINDOW_DAYS = 30
MAX_SECONDS_PER_DAY = 8 * 3600
WORD = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*")


@dataclass
class DayStat:
    """One calendar day of study activity."""

    date: str
    minutes: int = 0
    reviewed: int = 0
    retained: int = 0
    words: int = 0
    lookups: int = 0
    words_read: int = 0
    wpm: int = 0
    interruptions: int = 0
    article_ids: list[int] = field(default_factory=list)


@dataclass
class RecentArticle:
    id: int
    title: str
    source: str | None
    progress: int
    date: str


@dataclass
class Skill:
    label: str
    score: int
    hint: str
    has_sample: bool


@dataclass
class Report:
    days: list[DayStat]
    articles: list[RecentArticle]
    skills: list[Skill]
    forecast: list[int]
    total_cards: int
    due_today: int
    goals: StudyGoals
    streak_days: int
    goal_met_days: int
    lookup_density: float
    reading_speed_trend: list[tuple[str, int]]


def ai_summary_evidence(report: Report) -> dict:
    """Select recorded evidence for the 30-day AI explanation."""
    days = report.days[-30:]
    return {
        "days": 30,
        "reading_minutes": sum(day.minutes for day in days),
        "reviews": sum(day.reviewed for day in days),
        "retained": sum(day.retained for day in days),
        "new_words": sum(day.words for day in days),
        "due_today": report.due_today,
        "skills": [{"label": item.label, "score": item.score, "hint": item.hint}
                   for item in report.skills if item.has_sample],
    }


def build_report(
    session: Session,
    *,
    user_id: int,
    today: date | None = None,
    offset_minutes: int | None = None,
    now: datetime | None = None,
) -> Report:
    """Assemble the report window ending on ``today`` (local).

    Both the anchor date and the offset default to the server's own clock: the
    local edition runs on the same machine as the browser, so its time zone is
    the learner's. A remote client may override either.
    """
    moment = now or utcnow()
    offset = local_offset_minutes() if offset_minutes is None else offset_minutes
    anchor = today or _local_date(moment, offset)
    start = anchor - timedelta(days=CALENDAR_DAYS - 1)

    days = {
        (start + timedelta(days=index)).isoformat(): DayStat(
            date=(start + timedelta(days=index)).isoformat()
        )
        for index in range(CALENDAR_DAYS)
    }

    goals = _goals(session, user_id=user_id)
    word_counts = _article_word_counts(session)

    for session_row in session.scalars(
        select(ReadingSession).where(ReadingSession.user_id == user_id)
    ):
        stat = days.get(session_row.day)
        if stat is None:
            continue
        stat.minutes += round(session_row.seconds / 60)
        stat.words_read += word_counts.get(session_row.article_ref, 0)
        if session_row.article_ref not in stat.article_ids:
            stat.article_ids.append(session_row.article_ref)

    for stat in days.values():
        if stat.minutes:
            stat.wpm = round(stat.words_read / stat.minutes)

    for event in session.scalars(
        select(SenseEventLog).where(
            SenseEventLog.user_id == user_id,
            SenseEventLog.event_type.in_(("lookup_hit", "lookup_miss")),
        )
    ):
        key = _local_date(event.created_at, offset).isoformat()
        if key in days:
            days[key].lookups += 1

    for event in session.scalars(
        select(ParagraphEvent).where(
            ParagraphEvent.user_id == user_id,
            ParagraphEvent.event_type == "paragraph_exit",
        )
    ):
        key = _local_date(event.created_at, offset).isoformat()
        dwell = event.dwell_seconds
        if key in days and (dwell is None or dwell < 2 or dwell > 300):
            days[key].interruptions += 1

    for log in session.scalars(select(ReviewLog).where(ReviewLog.user_id == user_id)):
        key = _local_date(log.reviewed_at, offset).isoformat()
        stat = days.get(key)
        if stat is None:
            continue
        stat.reviewed += 1
        if log.rating >= 3:
            stat.retained += 1

    for card in session.scalars(select(ReviewCard).where(ReviewCard.user_id == user_id, ReviewCard.suspended.is_(False))):
        key = _local_date(card.created_at, offset).isoformat()
        stat = days.get(key)
        if stat is not None:
            stat.words += 1

    ordered = [days[key] for key in sorted(days)]
    cards = list(session.scalars(select(ReviewCard).where(ReviewCard.user_id == user_id, ReviewCard.suspended.is_(False))))
    total_cards = len(cards)
    due_today = sum(1 for card in cards if as_utc(card.due_at) <= as_utc(moment))
    return Report(
        days=ordered,
        articles=_recent_articles(session, user_id=user_id, limit=RECENT_ARTICLES),
        skills=_skills(session, user_id=user_id, days=ordered),
        forecast=_forecast(session, user_id=user_id, now=moment),
        total_cards=total_cards,
        due_today=due_today,
        goals=goals,
        streak_days=_streak(ordered, anchor),
        goal_met_days=sum(
            1 for day in ordered[-30:]
            if day.minutes >= goals.daily_minutes
            and day.words >= goals.daily_words
            and len(day.article_ids) >= goals.daily_articles
        ),
        lookup_density=_lookup_density(ordered),
        reading_speed_trend=[
            (day.date, day.wpm) for day in ordered if day.minutes > 0
        ],
    )


def _goals(session: Session, *, user_id: int) -> StudyGoals:
    user = session.get(User, user_id)
    raw = (user.settings or {}).get("goals") if user else None
    if isinstance(raw, dict):
        try:
            return StudyGoals.model_validate(raw)
        except Exception:
            pass
    return StudyGoals()


def _article_word_counts(session: Session) -> dict[int, int]:
    counts: dict[int, int] = {}
    for article_id, text in session.execute(
        select(Paragraph.article_id, Paragraph.text)
    ).all():
        counts[article_id] = counts.get(article_id, 0) + len(WORD.findall(text))
    return counts


def _streak(days: list[DayStat], anchor: date) -> int:
    streak = 0
    anchor_key = anchor.isoformat()
    for day in reversed(days):
        active = day.minutes > 0 or day.reviewed > 0
        if active:
            streak += 1
        elif day.date == anchor_key:
            continue
        else:
            break
    return streak


def _lookup_density(days: list[DayStat]) -> float:
    lookups = sum(day.lookups for day in days)
    words = sum(day.words_read for day in days)
    return round(1000 * lookups / words, 2) if words else 0.0


def _recent_articles(session: Session, *, user_id: int, limit: int) -> list[RecentArticle]:
    rows = session.execute(
        select(Article, LocalReadingState)
        .join(LocalReadingState, LocalReadingState.article_id == Article.id)
        .where(article_scope(user_id), LocalReadingState.user_id == user_id, LocalReadingState.last_read_at.is_not(None))
        .order_by(LocalReadingState.last_read_at.desc())
        .limit(limit)
    ).all()
    return [
        RecentArticle(
            id=article.id,
            title=article.title,
            source=article.source,
            progress=min(100, round(state.fraction * 100)),
            date=state.last_read_at.date().isoformat() if state.last_read_at else "",
        )
        for article, state in rows
    ]


def _skills(session: Session, *, user_id: int, days: list[DayStat]) -> list[Skill]:
    cards = list(session.scalars(select(ReviewCard).where(ReviewCard.user_id == user_id, ReviewCard.suspended.is_(False))))
    total = len(cards)
    mastered = 0
    with_context = 0
    for card in cards:
        if card.context:
            with_context += 1
        if card.state == "review" and card.stability >= 21:
            mastered += 1

    window = {day.date for day in days[-RETENTION_WINDOW_DAYS:]}
    reviewed = sum(day.reviewed for day in days if day.date in window)
    retained = sum(day.retained for day in days if day.date in window)
    active_days = sum(1 for day in days if day.date in window and (day.minutes or day.reviewed))

    return [
        Skill(
            label="词汇广度",
            score=round(100 * mastered / total) if total else 0,
            hint=f"{mastered} / {total} 个词已稳定记住",
            has_sample=total > 0,
        ),
        Skill(
            label="记忆保持",
            score=round(100 * retained / reviewed) if reviewed else 0,
            hint=f"近 30 天 {reviewed} 次复习中记得 {retained} 次",
            has_sample=reviewed > 0,
        ),
        Skill(
            label="阅读投入",
            score=round(100 * active_days / RETENTION_WINDOW_DAYS),
            hint=f"近 30 天有 {active_days} 天在读",
            has_sample=active_days > 0,
        ),
        Skill(
            label="语境完整",
            score=round(100 * with_context / total) if total else 0,
            hint=f"{with_context} / {total} 个词保留了原文语境",
            has_sample=total > 0,
        ),
    ]


def _forecast(session: Session, *, user_id: int, now: datetime, days: int = 30) -> list[int]:
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    counts = [0] * days
    for card in session.scalars(select(ReviewCard).where(ReviewCard.user_id == user_id, ReviewCard.suspended.is_(False))):
        index = int((as_utc(card.due_at) - start).total_seconds() / 86400)
        index = max(index, 0)
        if index < days:
            counts[index] += 1
    return counts


def record_reading(
    session: Session,
    *,
    user_id: int,
    article_ref: int,
    article_id,
    day: date,
    seconds: int,
    now: datetime | None = None,
) -> ReadingSession:
    """Add reading seconds to a day, capped so a forgotten tab cannot inflate it."""
    key = day.isoformat()
    row = session.scalars(
        select(ReadingSession).where(
            ReadingSession.user_id == user_id,
            ReadingSession.article_ref == article_ref,
            ReadingSession.day == key,
        )
    ).first()
    moment = now or utcnow()
    if row is None:
        row = ReadingSession(
            user_id=user_id,
            article_ref=article_ref,
            article_id=article_id,
            day=key,
            seconds=0,
            created_at=moment,
            updated_at=moment,
        )
        session.add(row)
    if article_id is not None:
        row.article_id = article_id
    row.seconds = min(row.seconds + seconds, MAX_SECONDS_PER_DAY)
    row.updated_at = moment
    session.commit()
    session.refresh(row)
    return row


def _local_date(value: datetime, offset_minutes: int) -> date:
    return (as_utc(value) + timedelta(minutes=offset_minutes)).date()


def local_offset_minutes() -> int:
    """The server's current offset east of UTC, in minutes."""
    offset = datetime.now().astimezone().utcoffset()
    return int((offset or timedelta()).total_seconds() // 60)
