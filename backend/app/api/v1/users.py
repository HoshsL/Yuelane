"""Local profile endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.core.config import DEFAULT_FEEDS
from app.core.identity import DEFAULT_USER_ID, current_user_id
from app.core.time import utcnow
from app.db.session import get_db
from app.models.user import User
from app.providers.dictionary import get_dictionary_provider
from app.schemas.user import (
    BaselineIn,
    BaselineOut,
    UserCreate,
    UserMeOut,
    UserOut,
    UserSettingsIn,
)
from app.services import lexicon as lexicon_service
from app.services import mastery as mastery_service
from app.services import users as user_service

router = APIRouter(prefix="/users", tags=["users"])


def _out(user) -> UserOut:
    return UserOut.model_validate(user)


def _bootstrap(session: Session) -> None:
    """The profile list itself must work on a database nobody has used yet."""
    if session.get(User, DEFAULT_USER_ID) is None:
        session.add(User(id=DEFAULT_USER_ID, name="本机用户"))
        session.commit()


@router.get("/presets")
def list_preset_feeds() -> list[dict]:
    """The sources bundled with the project, for the profile page picker."""
    return [feed.model_dump(mode="json") for feed in DEFAULT_FEEDS]


@router.get("", response_model=list[UserOut])
def list_profiles(session: Session = Depends(get_db)) -> list[UserOut]:
    """List profiles available on this machine."""
    _bootstrap(session)
    return [_out(user) for user in user_service.list_users(session)]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_profile(payload: UserCreate, session: Session = Depends(get_db)) -> UserOut:
    _bootstrap(session)
    name = payload.name.strip()
    if any(user.name == name for user in user_service.list_users(session)):
        raise_api_error(409, "user_exists", "这个名字已经被使用")
    return _out(user_service.create_user(session, name=name))


@router.get("/me", response_model=UserMeOut)
def read_me(
    session: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> UserMeOut:
    """The acting profile, its settings and the feeds it will refresh."""
    user = session.get(User, user_id)
    feeds = user_service.effective_feeds(session, user=user)
    return UserMeOut(
        profile=_out(user),
        settings=dict(user.settings or {}),
        feeds=[feed.model_dump(mode="json") for feed in feeds],
        feeds_from_profile=bool((user.settings or {}).get("feeds")),
    )


@router.patch("/me", response_model=UserMeOut)
def update_me(
    payload: UserSettingsIn,
    session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> UserMeOut:
    """Persist onboarding answers and profile settings."""
    user = session.get(User, user_id)
    user_service.update_settings(
        session,
        user=user,
        level_baseline=payload.level_baseline,
        feeds=payload.feeds,
        ai=payload.ai,
        onboarded=payload.onboarded,
    )
    feeds = user_service.effective_feeds(session, user=user)
    return UserMeOut(
        profile=_out(user),
        settings=dict(user.settings or {}),
        feeds=[feed.model_dump(mode="json") for feed in feeds],
        feeds_from_profile=bool((user.settings or {}).get("feeds")),
    )


@router.post("/me/baseline", response_model=BaselineOut)
def seed_baseline(
    payload: BaselineIn,
    session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> BaselineOut:
    """Initialise TideFade levels from the onboarding self-check.

    The words come from the local dictionary, so no model and no network call is
    involved. Repeating onboarding overwrites the profile's own baseline.
    """
    provider = get_dictionary_provider()
    values = (0.0, 0.35, 0.65, 0.92)
    applied = 0
    for item in payload.assessments:
        record = provider.find(item.sense_key)
        if record is None:
            continue
        sense = lexicon_service.ensure_sense(session, record)
        mastery = mastery_service.get_or_create_mastery(
            session, user_id=user_id, word_sense_id=sense.id
        )
        mastery.level = item.level
        mastery.mastery = values[item.level]
        mastery.consecutive_up = 0
        mastery.last_change_at = utcnow()
        applied += 1

    user = session.get(User, user_id)
    settings = dict(user.settings or {})
    settings["level_baseline"] = payload.summary
    user.settings = settings
    session.commit()
    return BaselineOut(applied=applied)


@router.delete("/{user_id}")
def remove_profile(
    user_id: int, session: Session = Depends(get_db)
) -> dict:
    """Remove a non-default profile; its private rows cascade away."""
    try:
        removed = user_service.delete_user(session, user_id=user_id)
    except user_service.LastProfileError:
        raise_api_error(422, "default_user_immutable", "默认档案不能删除")
    return {"removed": removed}
