"""First API version."""

from fastapi import APIRouter

from app.api.v1 import articles, health, labs

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(articles.router)
router.include_router(labs.router)
