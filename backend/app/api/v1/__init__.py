"""First API version."""

from fastapi import APIRouter

from app.api.v1 import articles, echo, health, insights, integrations, labs, lexicon, mastery, practice, review, tidemap, users, vocabulary

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(articles.router)
router.include_router(labs.router)
router.include_router(lexicon.router)
router.include_router(mastery.router)
router.include_router(tidemap.router)
router.include_router(echo.router)
router.include_router(vocabulary.router)
router.include_router(review.router)
router.include_router(insights.router)
router.include_router(users.router)
router.include_router(practice.router)
router.include_router(integrations.router)
