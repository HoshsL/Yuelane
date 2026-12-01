"""Shared test fixtures."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (importing registers every table on Base.metadata)
from app.db.base import Base
from app.db.session import get_db
from app.main import app

SENSE_KEY = "address#v#deal_with"


@pytest.fixture()
def client():
    """A client bound to a fresh in-memory database for each test."""
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture()
def stored_sense(client) -> int:
    """Store one occurrence of the "deal with" sense and return its id."""
    response = client.post(
        "/api/v1/lexicon/occurrences",
        json={
            "sense_key": SENSE_KEY,
            "article_id": 1,
            "sentence_id": 10,
            "surface": "address",
            "start_offset": 12,
            "end_offset": 19,
            "confidence": 0.9,
        },
    )
    assert response.status_code == 201
    return response.json()["word_sense_id"]
