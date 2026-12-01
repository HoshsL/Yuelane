"""Create the FastAPI application."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import router as v1_router
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_engine
from app import models as _models  # noqa: F401


@asynccontextmanager
async def lifespan(_: FastAPI):
    if get_settings().auto_create_schema:
        Base.metadata.create_all(bind=get_engine())
    yield


app = FastAPI(title="阅澜 Yuelane", version="0.2.0", lifespan=lifespan)
app.include_router(v1_router)
