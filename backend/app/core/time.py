"""Time helpers shared by models, schemas and services."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    """Return ``value`` in UTC.

    SQLite discards timezone information, so timestamps read back from the
    local database are naive and must be interpreted as UTC.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def iso_utc(value: datetime | None) -> str | None:
    """Format a datetime as an ISO 8601 UTC string for API responses."""
    if value is None:
        return None
    return as_utc(value).isoformat().replace("+00:00", "Z")
