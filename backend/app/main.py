"""Create the FastAPI application."""

from fastapi import FastAPI

from app.api.v1 import router as v1_router

app = FastAPI(title="阅澜 Yuelane", version="0.1.0")
app.include_router(v1_router)
