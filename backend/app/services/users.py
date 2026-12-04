"""Profile management and effective settings."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import OnlineFeed, get_settings
from app.core.time import utcnow
from app.models.account import Account
from app.models.analysis import IndependenceAssessment
from app.models.annotations import Annotation, FavoriteSentence
from app.models.article import LocalReadingState
from app.models.echo import EchoSeen
from app.models.learning import AssistanceRecord, SenseEventLog, UserSenseMastery
from app.models.practice import PracticeSession
from app.models.reading import ReadingSession
from app.models.review import ReviewCard, ReviewLog
from app.models.tidemap import ParagraphEvent
from app.models.user import User


def list_users(session: Session) -> list[User]:
    return list(session.scalars(select(User).where(User.id.not_in(select(Account.user_id))).order_by(User.id)))


def create_user(session: Session, *, name: str) -> User:
    user = User(name=name.strip())
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def update_settings(
    session: Session,
    *,
    user: User,
    level_baseline: dict | None = None,
    feeds: list[dict] | None = None,
    ai: dict | None = None,
    survey: dict | None = None,
    goals: dict | None = None,
    onboarded: bool = False,
) -> User:
    settings = dict(user.settings or {})
    if level_baseline is not None:
        settings["level_baseline"] = level_baseline
    if feeds is not None:
        settings["feeds"] = feeds
    if ai is not None:
        settings["ai"] = ai
    if goals is not None:
        settings["goals"] = goals
    if onboarded:
        if user.onboarded_at is None or "survey" not in settings:
            user.onboarded_at = utcnow()
        if survey is not None:
            settings["survey"] = survey
        settings.setdefault("survey", {})
    user.settings = settings
    session.commit()
    session.refresh(user)
    return user


def delete_user(session: Session, *, user_id: int) -> bool:
    user = session.get(User, user_id)
    if user is None or session.get(Account, user_id) is not None:
        return False
    for model in (
        ReviewLog, ReviewCard, ReadingSession, LocalReadingState, EchoSeen, ParagraphEvent,
        PracticeSession, AssistanceRecord, SenseEventLog, UserSenseMastery,
        Annotation, FavoriteSentence,
    ):
        session.execute(delete(model).where(model.user_id == user_id))
    session.execute(delete(IndependenceAssessment).where(IndependenceAssessment.learner_key == str(user_id)))
    session.delete(user)
    session.commit()
    return True


def effective_feeds(session: Session, *, user: User) -> list[OnlineFeed]:
    """Use the profile's chosen sources, falling back to deployment config."""
    if get_settings().auth_required:
        return []
    chosen = (user.settings or {}).get("feeds")
    if isinstance(chosen, list) and chosen:
        feeds: list[OnlineFeed] = []
        for item in chosen:
            try:
                feeds.append(OnlineFeed.model_validate(item))
            except Exception:
                # A bad setting must not break discovery; skip that entry.
                continue
        if feeds:
            return feeds
    return get_settings().article_feeds
