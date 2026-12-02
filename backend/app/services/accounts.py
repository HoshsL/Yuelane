"""Account credentials, session rotation and operator administration."""

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.time import utcnow
from app.models.account import Account, LoginSession
from app.models.user import User


class ExistingAccount(ValueError):
    """The requested account name is already registered."""


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3,
        maxmem=64 * 1024 * 1024, dklen=32,
    )


def create_account(session: Session, *, handle: str, password: str, admin: bool = False) -> Account:
    salt = secrets.token_bytes(16)
    password_hash = f"{salt.hex()}:{_derive(password, salt).hex()}"
    try:
        profile = User(name=handle, onboarded_at=utcnow())
        session.add(profile)
        session.flush()
        account = Account(user_id=profile.id, handle=handle, password_hash=password_hash, admin=admin)
        session.add(account)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise ExistingAccount(handle) from error
    return account


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def authenticate(session: Session, *, handle: str, password: str) -> Account | None:
    account = session.scalar(select(Account).where(Account.handle == handle))
    if account is None:
        _derive(password, b"\0" * 16)
        return None
    salt, expected = account.password_hash.split(":")
    matches = secrets.compare_digest(_derive(password, bytes.fromhex(salt)), bytes.fromhex(expected))
    return account if matches and account.active else None


def create_session(session: Session, *, account: Account, previous: str | None) -> str:
    moment = utcnow()
    session.execute(delete(LoginSession).where(LoginSession.expires_at <= moment))
    if previous:
        session.execute(delete(LoginSession).where(LoginSession.token_hash == _token_hash(previous)))
    token = secrets.token_urlsafe(32)
    session.add(LoginSession(
        token_hash=_token_hash(token), user_id=account.user_id,
        expires_at=moment + timedelta(hours=get_settings().session_hours),
    ))
    session.commit()
    return token


def verify_session(session: Session, token: str | None) -> Account | None:
    if not token or len(token) != 43:
        return None
    return session.scalar(
        select(Account).join(LoginSession, LoginSession.user_id == Account.user_id).where(
            LoginSession.token_hash == _token_hash(token), LoginSession.expires_at > utcnow(),
            Account.active.is_(True),
        )
    )


def end_session(session: Session, token: str | None) -> None:
    if token:
        session.execute(delete(LoginSession).where(LoginSession.token_hash == _token_hash(token)))
        session.commit()


def set_active(session: Session, account: Account, active: bool) -> None:
    account.active = active
    if not active:
        session.execute(delete(LoginSession).where(LoginSession.user_id == account.user_id))
    session.commit()
