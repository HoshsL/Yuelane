"""Shared API error construction.

Errors carry a stable machine-readable code so that the frontend can branch on
it without parsing prose.
"""

from typing import Any, NoReturn

from fastapi import HTTPException


def raise_api_error(
    status_code: int,
    code: str,
    message: str,
    detail: dict[str, Any] | None = None,
) -> NoReturn:
    """Raise an HTTP error whose body keeps the FastAPI ``detail`` shape."""
    payload: dict[str, Any] = {"code": code, "message": message}
    if detail:
        payload["detail"] = detail
    raise HTTPException(status_code=status_code, detail=payload)
