"""Local profiles.

The local edition runs without accounts: a profile is a named partition of
learning data on one machine, selected by the client and verified to exist. There
is no password, because a password on a local SQLite file protects nothing — it
would only be theatre. When authentication arrives, it adds credentials and a
session to this table rather than replacing it.
"""

from datetime import datetime

from sqlalchemy import DateTime, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.db.base import Base

DEFAULT_USER_ID = 1


class User(Base):
    """One local profile."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
