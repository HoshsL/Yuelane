"""Hosted deployment discovery, sessions and administrator operations."""

from collections import OrderedDict
from threading import Lock
from time import monotonic
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select

from app.api.errors import raise_api_error
from app.core.config import get_settings
from app.api.dependencies import Database, SESSION_COOKIE, optional_account, require_admin
from app.models.account import Account
from app.schemas.account import AccountCreate, AccountOut, AccountUpdate, Deployment, LoginIn
from app.services import accounts

router = APIRouter(tags=["deployment"])
_attempts: OrderedDict[str, tuple[float, int]] = OrderedDict()
_attempts_lock = Lock()


def _limit_login(request: Request) -> None:
    host = request.client.host if request.client else ""
    now = monotonic()
    with _attempts_lock:
        while _attempts and next(iter(_attempts.values()))[0] + 60 <= now:
            _attempts.popitem(last=False)
        if host not in _attempts and len(_attempts) >= 1024:
            raise_api_error(429, "login_rate_limited", "登录请求过多，请稍后重试")
        start, count = _attempts.get(host, (now, 0))
        if count >= 20:
            raise_api_error(429, "login_rate_limited", "登录请求过多，请稍后重试")
        _attempts[host] = (start, count + 1)


def _deployment(account: Account | None) -> Deployment:
    hosted = get_settings().auth_required
    return Deployment(
        authentication_required=hosted, authenticated=account is not None,
        administration_enabled=hosted, can_administer=bool(account and account.admin),
        account=AccountOut.model_validate(account) if account else None,
    )


@router.get("/deployment", response_model=Deployment)
def deployment(response: Response, account: Annotated[Account | None, Depends(optional_account)]) -> Deployment:
    response.headers["Cache-Control"] = "no-store"
    return _deployment(account)


@router.post("/auth/session", response_model=Deployment)
def login(payload: LoginIn, request: Request, response: Response, db: Database) -> Deployment:
    settings = get_settings()
    if not settings.auth_required:
        raise_api_error(404, "authentication_unavailable", "本地版未启用登录")
    _limit_login(request)
    account = accounts.authenticate(db, handle=payload.handle, password=payload.password)
    if account is None:
        raise_api_error(401, "login_failed", "账户名或密码不正确")
    token = accounts.create_session(db, account=account, previous=request.cookies.get(SESSION_COOKIE))
    response.set_cookie(
        SESSION_COOKIE, token, max_age=settings.session_hours * 3600,
        httponly=True, secure=settings.session_cookie_secure, samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return _deployment(account)


@router.delete("/auth/session", status_code=204)
def logout(request: Request, db: Database) -> Response:
    if get_settings().auth_required:
        accounts.end_session(db, request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="strict",
                           secure=get_settings().session_cookie_secure)
    return response


@router.get("/admin/accounts", response_model=list[AccountOut], dependencies=[Depends(require_admin)])
def list_accounts(db: Database) -> list[Account]:
    return list(db.scalars(select(Account).order_by(Account.handle)))


@router.post("/admin/accounts", response_model=AccountOut, status_code=201, dependencies=[Depends(require_admin)])
def add_account(payload: AccountCreate, db: Database) -> Account:
    try:
        return accounts.create_account(db, handle=payload.handle, password=payload.password)
    except accounts.ExistingAccount:
        raise_api_error(409, "account_exists", "这个账户名已经被使用")


@router.patch("/admin/accounts/{user_id}", response_model=AccountOut)
def update_account(
    user_id: int, payload: AccountUpdate, db: Database, admin: Annotated[Account, Depends(require_admin)],
) -> Account:
    account = db.get(Account, user_id) if 0 < user_id < 2**31 else None
    if account is None:
        raise_api_error(404, "account_not_found", "未找到这个账户")
    if account.user_id == admin.user_id and not payload.active:
        raise_api_error(422, "cannot_disable_current_account", "当前登录的管理员账户不能停用")
    accounts.set_active(db, account, payload.active)
    return account
