"""Insights endpoints: the study report behind the reports page."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.article_access import require_hosted_article
from app.api.dependencies import current_user_id
from app.db.session import get_db
from app.schemas.insights import (
    DayStatOut,
    ReadingTimeIn,
    RecentArticleOut,
    ReportOut,
    SkillOut,
    SpeedPointOut,
)
from app.services import insights as insights_service

router = APIRouter(prefix="/insights", tags=["insights"])


@router.post("/reading-time", status_code=status.HTTP_204_NO_CONTENT)
def record_reading_time(
    payload: ReadingTimeIn, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> None:
    """Accumulate foreground reading time into the learner's local day."""
    require_hosted_article(session, user_id=user_id, reference=payload.article_ref)
    if payload.article_id is not None:
        require_hosted_article(session, user_id=user_id, reference=payload.article_id)
    insights_service.record_reading(
        session,
        user_id=user_id,
        article_ref=payload.article_ref,
        article_id=payload.article_id,
        day=payload.day,
        seconds=payload.seconds,
    )


@router.get("/report", response_model=ReportOut)
def report(
    session: Session = Depends(get_db),
    today: date | None = Query(default=None),
    offset_minutes: int | None = Query(default=None, ge=-840, le=840),
    user_id: int = Depends(current_user_id),
) -> ReportOut:
    """Return the study window, recent articles and derived ability axes.

    ``today`` and ``offset_minutes`` come from the browser: a study calendar is
    counted in the learner's local days, not the server's.
    """
    built = insights_service.build_report(
        session, user_id=user_id, today=today, offset_minutes=offset_minutes
    )
    return ReportOut(
        days=[
            DayStatOut(
                date=day.date,
                minutes=day.minutes,
                reviewed=day.reviewed,
                retained=day.retained,
                words=day.words,
                lookups=day.lookups,
                words_read=day.words_read,
                wpm=day.wpm,
                interruptions=day.interruptions,
                article_ids=day.article_ids,
            )
            for day in built.days
        ],
        articles=[
            RecentArticleOut(
                id=article.id,
                title=article.title,
                source=article.source,
                progress=article.progress,
                date=article.date,
            )
            for article in built.articles
        ],
        skills=[
            SkillOut(label=skill.label, score=skill.score, hint=skill.hint, has_sample=skill.has_sample)
            for skill in built.skills
        ],
        forecast=built.forecast,
        total_cards=built.total_cards,
        due_today=built.due_today,
        goals=built.goals,
        streak_days=built.streak_days,
        goal_met_days=built.goal_met_days,
        lookup_density=built.lookup_density,
        reading_speed_trend=[
            SpeedPointOut(date=date, wpm=wpm)
            for date, wpm in built.reading_speed_trend
        ],
    )
