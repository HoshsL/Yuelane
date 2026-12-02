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
from app.core.config import get_settings
from app.core.identity import DEFAULT_USER_ID
from app.models.user import User
from app.providers.dictionary import get_dictionary_provider
from tests.ids import ARTICLE_1, SENTENCE_10

SENSE_KEY = "address#v#deal_with"


@pytest.fixture(autouse=True)
def isolate_dictionary(monkeypatch):
    """Keep tests hermetic: never read a dictionary installed on this machine."""
    monkeypatch.setenv("YUELANE_ECDICT_PATH", "")
    get_settings.cache_clear()
    get_dictionary_provider.cache_clear()
    yield
    get_dictionary_provider.cache_clear()
    get_settings.cache_clear()


@pytest.fixture()
def client(monkeypatch):
    """A client bound to a fresh in-memory database for each test."""
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as seed:
        seed.add(User(id=DEFAULT_USER_ID, name="本机用户"))
        seed.commit()

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setenv("YUELANE_ECDICT_PATH", "")
    # The app creates tables on startup; keep that off so a test run never
    # touches the database file the developer uses for the local edition.
    monkeypatch.setenv("YUELANE_AUTO_CREATE_SCHEMA", "false")
    get_settings.cache_clear()
    get_dictionary_provider.cache_clear()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        get_dictionary_provider.cache_clear()
        get_settings.cache_clear()


@pytest.fixture()
def stored_sense(client) -> int:
    """Store one occurrence of the "deal with" sense and return its id."""
    response = client.post(
        "/api/v1/lexicon/occurrences",
        json={
            "sense_key": SENSE_KEY,
            "article_id": ARTICLE_1,
            "sentence_id": SENTENCE_10,
            "surface": "address",
            "start_offset": 12,
            "end_offset": 19,
            "confidence": 0.9,
        },
    )
    assert response.status_code == 201
    return response.json()["word_sense_id"]
