from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.session import get_engine, get_session_factory
from app.main import app
from app.repositories import articles as article_queries

BASE = "/api/v1/articles"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    database_url = f"sqlite:///{(tmp_path / 'library.db').as_posix()}"
    monkeypatch.setenv("YUELANE_DATABASE_URL", database_url)
    get_settings.cache_clear()
    migration_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(migration_config, "head")
    try:
        with TestClient(app) as http:
            yield http
    finally:
        get_session_factory.cache_clear()
        get_engine().dispose()
        get_engine.cache_clear()
        get_settings.cache_clear()


def test_fresh_database_contains_no_mock_articles(client):
    response = client.get(f"{BASE}/editorial")
    assert response.status_code == 200
    assert response.json() == {"featured": None, "picks": []}
    assert client.get(BASE).json() == {"items": [], "has_more": False}


def test_editorial_response_from_mock_repository(client, monkeypatch):
    feature = SimpleNamespace(
        id=100, title="Mock feature", source=None, author=None, topic="science",
        intro=None, cover_key=None, reading_minutes=1,
        reading=SimpleNamespace(paragraph_index=0, paragraph_offset=0, fraction=0, bookmarked=False),
    )
    monkeypatch.setattr(article_queries, "editorial_articles", lambda db: [feature])
    assert client.get(f"{BASE}/editorial").json()["featured"]["title"] == feature.title
    assert client.get(BASE).json()["items"] == []


def test_import_search_and_reading_state_are_persisted(client):
    response = client.post(BASE, json={
        "title": "  A field note with 100% focus  ",
        "author": "Taylor",
        "source": "Test source",
        "topic": "science",
        "text": "First line\r\nwrapped in the same paragraph.\r\n \r\nSecond paragraph.",
    })
    assert response.status_code == 201
    article = response.json()
    path = f'{BASE}/{article["id"]}'
    assert article["title"] == "A field note with 100% focus"
    assert article["paragraphs"] == [
        {"position": 0, "text": "First line wrapped in the same paragraph."},
        {"position": 1, "text": "Second paragraph."},
    ]

    position = {"paragraph_index": 1, "paragraph_offset": 0.4, "fraction": 0.75}
    assert client.put(path + "/progress", json=position).status_code == 200
    assert client.put(path + "/bookmark", json={"bookmarked": True}).status_code == 200
    assert client.put(path + "/progress", json={**position, "paragraph_index": 9}).status_code == 422
    assert client.get(path).json()["reading"] == {**position, "bookmarked": True}

    listed = client.get(BASE, params={"q": "%", "topic": "science", "bookmarked": True}).json()
    assert [item["id"] for item in listed["items"]] == [article["id"]]
    assert client.get(BASE, params={"topic": "culture", "bookmarked": True}).json()["items"] == []
    assert client.get(BASE, params={"q": "taylor"}).json()["items"][0]["id"] == article["id"]


def test_invalid_import_and_bounds(client):
    assert client.post(BASE, json={"title": "Note", "text": " \n "}).status_code == 422
    assert client.get(f"{BASE}/2000").status_code == 404
    assert client.get(BASE, params={"limit": 25}).status_code == 422
    for title in ("First article", "Second article"):
        assert client.post(BASE, json={"title": title, "text": "Article body."}).status_code == 201
    left = client.get(BASE, params={"limit": 1}).json()
    right = client.get(BASE, params={"limit": 1, "offset": 1}).json()
    assert left["has_more"] is True
    assert left["items"][0]["id"] != right["items"][0]["id"]
