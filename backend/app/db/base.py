"""Shared SQLAlchemy declarative base; no business models are registered yet."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
