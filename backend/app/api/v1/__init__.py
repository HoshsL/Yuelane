"""First API version."""

from fastapi import APIRouter

from app.api.v1 import articles, health

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(articles.router)
