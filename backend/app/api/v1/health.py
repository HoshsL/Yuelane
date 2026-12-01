"""A process-level health check."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Report that the API process is accepting requests."""
    return {"status": "ok"}
