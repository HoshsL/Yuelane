"""Create the FastAPI application."""

from fastapi import FastAPI

from app.api.v1.echo import router as echo_router
from app.api.v1.health import router as health_router
from app.api.v1.lexicon import router as lexicon_router
from app.api.v1.mastery import router as mastery_router
from app.api.v1.tidemap import router as tidemap_router

app = FastAPI(title="阅澜 Yuelane", version="0.1.0")
app.include_router(health_router, prefix="/api/v1")
app.include_router(lexicon_router, prefix="/api/v1")
app.include_router(mastery_router, prefix="/api/v1")
app.include_router(tidemap_router, prefix="/api/v1")
app.include_router(echo_router, prefix="/api/v1")
