"""Portable profile backup contracts."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.time import iso_utc
from app.models.user import User


class BackupProfile(BaseModel):
    name: str = Field(max_length=60)
    settings: dict = Field(default_factory=dict)
    onboarded_at: str | None = None


class BackupOut(BaseModel):
    format: Literal["yuelane-backup"]
    version: Literal[1]
    exported_at: str
    profile: BackupProfile
    senses: list[dict[str, Any]]
    articles: list[dict[str, Any]]
    article_refs: list[dict[str, Any]]
    rows: dict[str, list[dict[str, Any]]]


class BackupIn(BaseModel):
    format: Literal["yuelane-backup"]
    version: Literal[1]
    profile: BackupProfile
    senses: list[dict[str, Any]] = Field(default_factory=list, max_length=50_000)
    articles: list[dict[str, Any]] = Field(default_factory=list, max_length=5_000)
    article_refs: list[dict[str, Any]] = Field(default_factory=list, max_length=5_000)
    rows: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)


class BackupSummaryOut(BaseModel):
    restored: bool
    profile: str
    counts: dict[str, int]


def profile_out(user: User) -> BackupProfile:
    return BackupProfile(
        name=user.name,
        settings=dict(user.settings or {}),
        onboarded_at=iso_utc(user.onboarded_at),
    )
