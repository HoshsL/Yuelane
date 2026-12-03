"""Deployment discovery, login and account administration contracts."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Handle = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{2,47}$",
)]


class LoginIn(BaseModel):
    handle: Handle
    password: str = Field(min_length=1, max_length=256)


class AccountCreate(LoginIn):
    password: str = Field(min_length=12, max_length=256)


class AccountUpdate(BaseModel):
    active: bool


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    handle: str
    active: bool
    admin: bool


class Deployment(BaseModel):
    authentication_required: bool
    authenticated: bool
    administration_enabled: bool
    can_administer: bool
    account: AccountOut | None = None
