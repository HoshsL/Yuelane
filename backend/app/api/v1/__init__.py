"""First API version."""

from fastapi import APIRouter, Depends

from app.api.v1 import (
    accounts, annotations, articles, backups, echo, health, insights, integrations, labs,
    lexicon, mastery, practice, review, tidemap, users, vocabulary,
)
from app.api.dependencies import require_authenticated

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(accounts.router)
for feature in (articles, annotations, backups, labs, lexicon, mastery, tidemap, echo, vocabulary, review, insights, users, practice, integrations):
    router.include_router(feature.router, dependencies=[Depends(require_authenticated)])
