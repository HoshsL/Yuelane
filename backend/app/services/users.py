"""Profile management and effective settings."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import OnlineFeed, get_settings
from app.core.identity import DEFAULT_USER_ID
from app.core.config import OnlineFeed, get_settings
from app.core.time import utcnow
from app.models.user import User


class LastProfileError(ValueError):
    """The default profile cannot be removed."""


def list_users(session: Session) -> list[User]:
    return list(session.scalars(select(User).order_by(User.id)))


def create_user(session: Session, *, name: str) -> User:
    # Secondary profiles are created from inside an already onboarded app;
    # there is no second welcome flow to complete.
    user = User(name=name.strip(), onboarded_at=utcnow())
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
    onboarded: bool = True,
) -> User:
    settings = dict(user.settings or {})
    if level_baseline is not None:
        settings["level_baseline"] = level_baseline
    if feeds is not None:
        settings["feeds"] = feeds
    if ai is not None:
        settings["ai"] = ai
    user.settings = settings
    if onboarded and user.onboarded_at is None:
        user.onboarded_at = utcnow()
    session.commit()
    session.refresh(user)
    return user


def delete_user(session: Session, *, user_id: int) -> bool:
    if user_id == DEFAULT_USER_ID:
        raise LastProfileError("默认档案不能删除")
    user = session.get(User, user_id)
    if user is None:
        return False
    session.delete(user)
    session.commit()
    return True


def effective_feeds(session: Session, *, user: User) -> list[OnlineFeed]:
    """Use the profile's chosen sources, falling back to deployment config."""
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
