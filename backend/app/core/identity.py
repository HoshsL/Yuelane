"""Resolve local profiles or verified hosted sessions."""

from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.core.config import get_settings
from app.db.session import get_db
from app.models.account import Account
from app.models.user import User
from app.services.accounts import verify_session

DEFAULT_USER_ID = 1
USER_HEADER = "X-Yuelane-User"
SESSION_COOKIE = "yuelane_session"
Database = Annotated[Session, Depends(get_db)]


def optional_account(request: Request, session: Database) -> Account | None:
    if get_settings().auth_required:
        return verify_session(session, request.cookies.get(SESSION_COOKIE))
    return None


def require_authenticated(account: Annotated[Account | None, Depends(optional_account)]) -> None:
    if get_settings().auth_required and account is None:
        raise_api_error(401, "authentication_required", "请登录后继续")


def require_local_mode() -> None:
    if get_settings().auth_required:
        raise_api_error(404, "local_profiles_unavailable", "账户模式由管理员管理档案")


def require_admin(account: Annotated[Account | None, Depends(optional_account)]) -> Account:
    if not get_settings().auth_required:
        raise_api_error(404, "administration_unavailable", "本地版未启用账户管理")
    require_authenticated(account)
    if account is None or not account.admin:
        raise_api_error(403, "administrator_required", "此操作需要管理员权限")
    return account


def current_user_id(
    session: Database,
    account: Annotated[Account | None, Depends(optional_account)],
    x_yuelane_user: Annotated[str | None, Header()] = None,
) -> int:
    """Use an authenticated account in hosted mode and a profile in local mode."""
    if get_settings().auth_required:
        require_authenticated(account)
        assert account is not None
        return account.user_id
    try:
        user_id = int(x_yuelane_user) if x_yuelane_user is not None else DEFAULT_USER_ID
    except ValueError:
        user_id = 0
    if not 0 < user_id < 2**31 or session.get(User, user_id) is None or session.get(Account, user_id) is not None:
        raise_api_error(401, "user_not_found", "用户档案不存在，请重新选择")
    return user_id
