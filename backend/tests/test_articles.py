from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.session import get_engine, get_session_factory
from app.main import app
from app.models.echo import EchoSentence
from app.models.lexicon import WordOccurrence
from app.models.user import User
from app.repositories import articles as article_queries
from app.services import article_feeds

BASE = "/api/v1/articles"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    database_url = f"sqlite:///{(tmp_path / 'library.db').as_posix()}"
    monkeypatch.setenv("YUELANE_DATABASE_URL", database_url)
    get_settings.cache_clear()
    # An engine cached by another test module would point at a different
    # database, leaving the migration and the app on two different files.
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    migration_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(migration_config, "head")
    with get_session_factory()() as seed:
        seed.add(User(id=1, name="本机用户"))
        seed.commit()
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


def test_discovery_groups_persist_and_bookmarks_span_the_library(client):
    article = client.post(BASE, json={"title": "A personal note", "text": "First paragraph.\n\nSecond paragraph."}).json()
    path = f'{BASE}/{article["id"]}'
    assert article["origin"] == "imported"
    assert client.get(f"{BASE}/discovery").json()["continuation"] is None
    assert client.get(BASE, params={"origin": "online"}).json()["items"] == []
    group = client.post(f"{BASE}/groups", json={"name": " Weekend "}).json()
    assert group["name"] == "Weekend"
    assert client.post(f"{BASE}/groups", json={"name": "Weekend"}).status_code == 409
    assert client.put(path + "/group", json={"group_id": 999}).status_code == 404
    assert client.put(path + "/group", json={"group_id": group["id"]}).json()["group_id"] == group["id"]
    assert client.get(BASE, params={"group_id": 0}).json()["items"] == []
    assert client.get(BASE, params={"group_id": group["id"]}).json()["items"][0]["id"] == article["id"]
    assert client.put(path + "/group", json={"group_id": None}).json()["group_id"] is None
    assert client.put(path + "/bookmark", json={"bookmarked": True}).status_code == 200
    assert client.get(BASE, params={"bookmarked": True}).json()["items"][0]["id"] == article["id"]
    position = {"paragraph_index": 0, "paragraph_offset": 0, "fraction": 0}
    assert client.put(path + "/progress", json=position).status_code == 200
    assert client.get(f"{BASE}/discovery").json()["continuation"] is None
    assert client.get(path).json()["has_history"]
    assert client.put(path + "/progress", json={**position, "fraction": 0.5}).status_code == 200
    assert client.get(f"{BASE}/discovery").json()["continuation"]["has_history"]
    assert client.put(path + "/progress", json={**position, "fraction": 1}).status_code == 200
    assert client.get(f"{BASE}/discovery").json()["continuation"] is None


def test_full_text_feed_refresh_and_combined_filters(client, monkeypatch):
    monkeypatch.setenv("YUELANE_ARTICLE_FEEDS", """[
      {"url":"https://source.example/rss","source":"Source","topic":"science","difficulty":"intermediate"},
      {"url":"https://unavailable.example/rss","source":"Unavailable"}
    ]""")
    get_settings.cache_clear()

    def fetch(url):
        if "unavailable" in url:
            raise TimeoutError
        return """<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
          <item><title>A field report</title><link>https://source.example/report</link>
          <content:encoded><![CDATA[<p><img src="/covers/field-report.jpg" width="800"></p><p>Clean text.</p><script>Hidden</script><p>Second paragraph.</p>]]></content:encoded></item>
          <item><title>Excerpt only</title><link>https://source.example/excerpt</link><description>Preview.</description></item>
        </channel></rss>"""

    monkeypatch.setattr(article_feeds, "_fetch_feed", fetch)
    assert client.get(f"{BASE}/discovery").json()["feeds_configured"]
    assert client.post(f"{BASE}/online/refresh").json() == {"added": 1, "failed": 1}
    assert client.post(f"{BASE}/online/refresh").json() == {"added": 0, "failed": 1}
    filters = {"origin": "online", "difficulty": "intermediate", "duration": "short", "topic": "science"}
    records = client.get(BASE, params=filters).json()["items"]
    assert len(records) == 1
    article = records[0]
    assert article["original_url"] == "https://source.example/report"
    assert article["cover_url"] == "https://source.example/covers/field-report.jpg"
    assert article["cover"]["src"] == "https://source.example/covers/field-report.jpg"
    assert client.get(BASE, params={**filters, "duration": "long"}).json()["items"] == []
    assert client.get(BASE, params={"origin": "imported"}).json()["items"] == []
    path = f'{BASE}/{article["id"]}'
    assert [item["text"] for item in client.get(path).json()["paragraphs"]] == ["Clean text.", "Second paragraph."]
    assert client.get(f"{BASE}/discovery").json()["recommended"]["id"] == article["id"]
    assert client.put(path + "/group", json={"group_id": None}).status_code == 422


def test_discovery_migration_keeps_existing_imports_and_progress(client):
    created = client.post(BASE, json={"title": "Existing article", "text": "Existing text."}).json()
    path = f'{BASE}/{created["id"]}'
    position = {"paragraph_index": 0, "paragraph_offset": 0.4, "fraction": 0.5}
    assert client.put(path + "/progress", json=position).status_code == 200
    assert client.put(path + "/bookmark", json={"bookmarked": True}).status_code == 200
    get_engine().dispose()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.downgrade(config, "v2")
    command.upgrade(config, "head")
    existing = client.get(path).json()
    assert existing["origin"] == "imported" and existing["group_id"] is None
    assert existing["difficulty_score"] == created["difficulty_score"]
    assert existing["paragraphs"] == created["paragraphs"]
    assert existing["reading"] == {**position, "bookmarked": True}


def test_discovery_matches_difficulty_to_each_profile(client):
    simple = client.post(BASE, json={
        "title": "A day at sea", "text": "The sea is calm. We can take a boat.",
    }).json()
    advanced = client.post(BASE, json={
        "title": "A study of inference",
        "text": "Competing interpretations of environmental instability frequently underestimate interconnected mechanisms, intergenerational consequences, and methodological uncertainty across observational disciplines.",
    }).json()
    other = client.post("/api/v1/users", json={"name": "进阶读者"}).json()
    headers = {"X-Yuelane-User": str(other["id"])}
    with get_session_factory()() as db:
        db.get(User, 1).settings = {"survey": {"level_index": "0"}}
        db.get(User, other["id"]).settings = {"survey": {"level_index": "3"}}
        db.commit()

    assert simple["difficulty"] == "easy"
    assert advanced["difficulty"] == "advanced"
    assert client.get(f"{BASE}/discovery").json()["recommended"]["id"] == simple["id"]
    matched = client.get(f"{BASE}/discovery", headers=headers).json()
    assert matched["recommended"]["id"] == advanced["id"]
    assert matched["recommendation_reason"] == "按你填写的阅读水平匹配难度。"

    progress = {"paragraph_index": 0, "paragraph_offset": 1, "fraction": 1}
    client.put(f"{BASE}/{advanced['id']}/progress", json=progress, headers=headers).raise_for_status()
    assert client.get(f"{BASE}/discovery", headers=headers).json()["recommended"]["id"] == simple["id"]


def test_import_indexes_sentences_and_opening_marks_senses(client):
    created = client.post(BASE, json={
        "title": "Address the problem",
        "text": "We must address the problem quickly. The report is long.",
    }).json()
    article_uid = UUID(created["uid"])

    with get_session_factory()() as session:
        indexed = session.scalars(
            select(EchoSentence).where(EchoSentence.article_id == article_uid)
        ).all()
        assert [row.text for row in indexed] == [
            "We must address the problem quickly.",
            "The report is long.",
        ]
        assert session.scalar(select(func.count()).select_from(WordOccurrence)) == 0

    assert client.get(f'{BASE}/{created["id"]}').status_code == 200

    with get_session_factory()() as session:
        marks = session.scalar(select(func.count()).select_from(WordOccurrence))
    assert marks >= 1

    assert client.get(f'{BASE}/{created["id"]}').status_code == 200
    with get_session_factory()() as session:
        assert session.scalar(select(func.count()).select_from(WordOccurrence)) == marks
