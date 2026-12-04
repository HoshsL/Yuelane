"""Local profiles and data isolation."""

from contextlib import closing

from sqlalchemy import func, select

from app.core.time import utcnow
from app.db.session import get_db
from app.main import app
from app.models.annotations import Annotation, FavoriteSentence
from app.models.user import User

from tests.conftest import SENSE_KEY


def test_default_profile_exists_on_a_fresh_database(client) -> None:
    users = client.get("/api/v1/users").json()

    assert [user["name"] for user in users] == ["本机用户"]
    me = client.get("/api/v1/users/me").json()
    assert me["profile"]["name"] == "本机用户"
    assert me["profile"]["onboarded_at"] is None


def test_a_profile_can_be_created_and_selected(client) -> None:
    created = client.post("/api/v1/users", json={"name": "小陈"})
    assert created.status_code == 201

    headers = {"X-Yuelane-User": str(created.json()["id"])}
    me = client.get("/api/v1/users/me", headers=headers).json()

    assert me["profile"]["name"] == "小陈"


def test_an_unknown_profile_is_rejected(client) -> None:
    response = client.get("/api/v1/users/me", headers={"X-Yuelane-User": "999"})

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "user_not_found"


def test_profiles_do_not_share_a_notebook(client) -> None:
    client.post("/api/v1/vocabulary", json={"sense_key": SENSE_KEY})
    assert client.get("/api/v1/vocabulary").json()["total"] == 1

    other = client.post("/api/v1/users", json={"name": "另一人"}).json()["id"]
    headers = {"X-Yuelane-User": str(other)}

    assert client.get("/api/v1/vocabulary", headers=headers).json()["total"] == 0
    assert client.get("/api/v1/review/queue", headers=headers).json()["total_cards"] == 0


def test_profiles_do_not_share_reading_progress(client) -> None:
    article = client.post(
        "/api/v1/articles", json={"title": "Test", "text": "A quiet harbour at dawn."}
    ).json()
    client.put(
        f"/api/v1/articles/{article['id']}/progress",
        json={"paragraph_index": 0, "paragraph_offset": 0.0, "fraction": 0.6},
    )
    assert client.get(f"/api/v1/articles/{article['id']}").json()["reading"]["fraction"] == 0.6

    other = client.post("/api/v1/users", json={"name": "另一人"}).json()["id"]
    headers = {"X-Yuelane-User": str(other)}

    assert client.get(f"/api/v1/articles/{article['id']}", headers=headers).json()["reading"]["fraction"] == 0
    assert client.get("/api/v1/insights/report").json()["articles"][0]["progress"] == 60
    assert client.get("/api/v1/insights/report", headers=headers).json()["articles"] == []


def test_onboarding_settings_are_saved_per_profile(client) -> None:
    response = client.patch(
        "/api/v1/users/me",
        json={
            "level_baseline": {"known": 8, "unknown": 4},
            "feeds": [{"url": "https://example.org/feed.xml", "source": "Example"}],
            "onboarded": True,
        },
    )

    body = response.json()
    assert body["profile"]["onboarded_at"]
    assert body["settings"]["level_baseline"]["known"] == 8
    assert [feed["source"] for feed in body["feeds"]] == ["Example"]
    assert body["feeds_from_profile"] is True


def test_every_profile_can_be_deleted(client) -> None:
    """Deleting the last profile returns the installation to the welcome state."""
    removed = client.delete("/api/v1/users/1")

    assert removed.json() == {"removed": True}
    assert client.get("/api/v1/users").json() == []
    assert client.get("/api/v1/users/me").status_code == 401


def test_deleting_a_profile_removes_its_private_data(client) -> None:
    other = client.post("/api/v1/users", json={"name": "临时"}).json()["id"]
    headers = {"X-Yuelane-User": str(other)}
    assert client.get("/api/v1/users/me", headers=headers).status_code == 200

    removed = client.delete(f"/api/v1/users/{other}")

    assert removed.json() == {"removed": True}
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401


def test_deleting_a_profile_removes_annotations_and_favorites(client) -> None:
    article = client.post("/api/v1/articles", json={
        "title": "Cleanup", "text": "We must address the problem.",
    }).json()["id"]
    other = client.post("/api/v1/users", json={"name": "临时"}).json()["id"]
    headers = {"X-Yuelane-User": str(other)}
    annotation = {
        "paragraph_index": 0, "sentence_index": 0,
        "start_offset": 9, "end_offset": 16, "kind": "highlight",
    }
    favorite = {
        "paragraph_index": 0, "sentence_index": 0,
        "text": "We must address the problem.",
    }
    for request_headers in ({}, headers):
        assert client.post(
            f"/api/v1/annotations/articles/{article}", json=annotation, headers=request_headers
        ).status_code == 201
        assert client.post(
            f"/api/v1/annotations/sentences/articles/{article}", json=favorite,
            headers=request_headers,
        ).status_code == 201

    assert client.delete(f"/api/v1/users/{other}").json() == {"removed": True}
    with closing(app.dependency_overrides[get_db]()) as sessions:
        db = next(sessions)
        counts = {
            model: dict(db.execute(select(model.user_id, func.count()).group_by(model.user_id)).all())
            for model in (Annotation, FavoriteSentence)
        }
    assert counts[Annotation] == {1: 1}
    assert counts[FavoriteSentence] == {1: 1}


def test_baseline_seeds_tidefade_levels(client) -> None:
    response = client.post(
        "/api/v1/users/me/baseline",
        json={
            "assessments": [
                {"sense_key": "address#v#deal_with", "level": 3},
                {"sense_key": "bank#n#riverside", "level": 0},
            ],
            "summary": {"known": 1, "partial": 0, "unknown": 1},
        },
    )

    assert response.json()["applied"] == 2
    mastery = client.get("/api/v1/mastery/1").json()
    assert mastery["level"] == 3


def test_a_fresh_install_has_no_profile_until_welcome(monkeypatch) -> None:
    """An empty database must stay empty; the welcome page creates the first user."""
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.base import Base
    from app.db.session import get_db
    from app.main import app

    engine = create_engine(
        "sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/users").json() == []
            assert client.get("/api/v1/users/me").status_code == 401

            created = client.post(
                "/api/v1/users/first",
                json={
                    "name": "小林",
                    "survey": {"goal": "读懂专业资料", "level_index": "2"},
                    "feeds": [{"url": "https://news.mit.edu/rss/topic/research", "source": "MIT News"}],
                },
            )
            assert created.status_code == 201
            assert created.json()["name"] == "小林"
            assert created.json()["onboarded_at"]

            me = client.get("/api/v1/users/me").json()
            assert me["profile"]["name"] == "小林"
            assert me["settings"]["survey"]["goal"] == "读懂专业资料"
            assert me["settings"]["survey"]["level_index"] == "2"
            assert [feed["source"] for feed in me["feeds"]] == ["MIT News"]
            assert me["feeds_from_profile"] is True

            assert client.post(
                "/api/v1/users/first", json={"name": "再来一次", "survey": {}}
            ).status_code == 409
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_new_profiles_complete_their_own_survey_explicitly(client) -> None:
    created = client.post("/api/v1/users", json={"name": "另一个人"}).json()
    headers = {"X-Yuelane-User": str(created["id"])}

    assert created["onboarded_at"] is None
    settings_only = client.patch("/api/v1/users/me", headers=headers, json={"feeds": []}).json()
    assert settings_only["profile"]["onboarded_at"] is None
    completed = client.patch("/api/v1/users/me", headers=headers, json={
        "survey": {"goal": "保持语感"}, "onboarded": True,
    }).json()
    assert completed["profile"]["onboarded_at"]
    assert completed["settings"]["survey"] == {"goal": "保持语感"}
    assert "survey" not in client.get("/api/v1/users/me").json()["settings"]


def test_legacy_provisional_timestamp_does_not_skip_the_survey(client) -> None:
    with closing(app.dependency_overrides[get_db]()) as sessions:
        db = next(sessions)
        legacy = User(name="旧档案", onboarded_at=utcnow(), settings={"feeds": []})
        db.add(legacy)
        db.commit()
        profile_id = legacy.id

    profiles = client.get("/api/v1/users").json()
    assert next(profile for profile in profiles if profile["id"] == profile_id)["onboarded_at"] is None
    headers = {"X-Yuelane-User": str(profile_id)}
    completed = client.patch("/api/v1/users/me", headers=headers, json={
        "survey": {"skipped": "true"}, "onboarded": True,
    }).json()
    assert completed["profile"]["onboarded_at"]
    assert completed["settings"] == {"feeds": [], "survey": {"skipped": "true"}}
