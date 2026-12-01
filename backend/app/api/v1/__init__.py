"""First API version."""

from fastapi import APIRouter

from app.api.v1 import articles, echo, health, labs, lexicon, mastery, tidemap

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(articles.router)
router.include_router(labs.router)
router.include_router(lexicon.router)
router.include_router(mastery.router)
router.include_router(tidemap.router)
router.include_router(echo.router)
