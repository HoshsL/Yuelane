"""Profile backup export, restore and lifecycle cleanup."""

import pytest
from sqlalchemy import func, select

from app.db.session import get_db
from app.main import app
from app.models.annotations import Annotation, FavoriteSentence


@pytest.fixture()
def seeded(client):
    article = client.post("/api/v1/articles", json={
        "title": "Backup reading",
        "source": "Local",
        "topic": "science",
        "text": "We must address the problem. It will not wait.",
    }).json()
    card = client.post("/api/v1/vocabulary", json={
        "sense_key": "address#v#deal_with",
        "context": "address the problem",
    }).json()
    client.patch(
        f"/api/v1/vocabulary/{card['word_sense_id']}/note",
        json={"note": "这里指处理问题"},
    )
    annotation = client.post(
        f"/api/v1/annotations/articles/{article['id']}",
        json={
            "paragraph_index": 0,
            "sentence_index": 0,
            "start_offset": 9,
            "end_offset": 16,
            "kind": "highlight",
            "note": "再看一次",
        },
    ).json()
    favorite = client.post(
        f"/api/v1/annotations/sentences/articles/{article['id']}",
        json={
            "paragraph_index": 0,
            "sentence_index": 0,
            "text": "We must address the problem.",
            "translation": "我们必须处理这个问题。",
        },
    ).json()
    client.put(f"/api/v1/articles/{article['id']}/progress", json={
        "paragraph_index": 0,
        "paragraph_offset": 0.5,
        "fraction": 0.5,
        "bookmarked": True,
    })
    client.patch("/api/v1/users/me", json={
        "goals": {
            "daily_minutes": 35,
            "daily_words": 7,
            "reminder_enabled": True,
            "reminder_time": "08:30",
        },
    })
    return article, card, annotation, favorite


def _session():
    generator = app.dependency_overrides[get_db]()
    return next(generator), generator


def test_export_contains_profile_and_private_rows(client, seeded):
    article, card, annotation, favorite = seeded
    response = client.get("/api/v1/backup/export")
    assert response.status_code == 200, response.text
    backup = response.json()

    assert backup["format"] == "yuelane-backup"
    assert backup["version"] == 1
    assert backup["profile"]["settings"]["goals"]["daily_minutes"] == 35
    assert any(row["note"] == "再看一次" for row in backup["rows"]["annotations"])
    assert backup["rows"]["favorite_sentences"][0]["translation"] == "我们必须处理这个问题。"
    assert backup["rows"]["review_cards"][0]["note"] == "这里指处理问题"
    assert backup["rows"]["reading_state"][0]["article_id"] == article["id"]
    assert backup["rows"]["groups"] == []
    assert any(sense["sense_key"] == "address#v#deal_with" for sense in backup["senses"])


def test_restore_recreates_deleted_data_and_settings(client, seeded):
    article, card, annotation, favorite = seeded
    backup = client.get("/api/v1/backup/export").json()

    assert client.delete(f"/api/v1/annotations/{annotation['id']}").status_code == 200
    assert client.delete(f"/api/v1/annotations/sentences/{favorite['id']}").status_code == 200
    assert client.delete(f"/api/v1/review/{card['card_id']}").status_code == 200
    client.patch("/api/v1/users/me", json={
        "goals": {
            "daily_minutes": 10,
            "daily_words": 2,
            "reminder_enabled": False,
            "reminder_time": "09:00",
        },
    })

    result = client.post("/api/v1/backup/restore", json=backup)
    assert result.status_code == 200, result.text
    assert result.json()["restored"] is True
    assert result.json()["counts"]["annotations"] == 1

    restored = client.get(f"/api/v1/annotations/articles/{article['id']}").json()
    assert len(restored["items"]) == 1
    assert restored["items"][0]["note"] == "再看一次"
    favorites = client.get(f"/api/v1/annotations/sentences/articles/{article['id']}").json()
    assert len(favorites["items"]) == 1
    cards = client.get("/api/v1/review/cards").json()
    assert len(cards) == 1
    assert cards[0]["note"] == "这里指处理问题"
    assert client.get("/api/v1/users/me").json()["goals"]["daily_minutes"] == 35

    again = client.post("/api/v1/backup/restore", json=backup)
    assert again.status_code == 200
    assert len(client.get("/api/v1/review/cards").json()) == 1
    assert len(client.get(f"/api/v1/annotations/articles/{article['id']}").json()["items"]) == 1


def test_restore_targets_only_the_acting_profile(client, seeded):
    article, card, annotation, favorite = seeded
    backup = client.get("/api/v1/backup/export").json()
    created = client.post("/api/v1/users", json={"name": "第二档案"})
    assert created.status_code == 201
    headers = {"X-Yuelane-User": "2"}

    assert client.post("/api/v1/backup/restore", json=backup, headers=headers).status_code == 200
    assert len(client.get(f"/api/v1/annotations/articles/{article['id']}").json()["items"]) == 1
    assert len(client.get(f"/api/v1/annotations/articles/{article['id']}", headers=headers).json()["items"]) == 1
    assert len(client.get("/api/v1/review/cards", headers=headers).json()) == 1

    session, generator = _session()
    try:
        counts = dict(session.execute(
            select(Annotation.user_id, func.count()).group_by(Annotation.user_id)
        ).all())
    finally:
        generator.close()
    assert counts == {1: 1, 2: 1}


def test_invalid_backup_is_rejected(client, seeded):
    backup = client.get("/api/v1/backup/export").json()
    bad_format = {**backup, "format": "other"}
    assert client.post("/api/v1/backup/restore", json=bad_format).status_code == 422
    bad_section = {**backup, "rows": {**backup["rows"], "unknown": []}}
    assert client.post("/api/v1/backup/restore", json=bad_section).status_code == 422


def test_deleting_profile_removes_annotations_and_favorites(client, seeded):
    article, card, annotation, favorite = seeded
    created = client.post("/api/v1/users", json={"name": "临时档案"})
    headers = {"X-Yuelane-User": "2"}
    backup = client.get("/api/v1/backup/export").json()
    assert client.post("/api/v1/backup/restore", json=backup, headers=headers).status_code == 200

    assert client.delete("/api/v1/users/2").json() == {"removed": True}
    session, generator = _session()
    try:
        counts = {
            "annotations": session.scalar(select(func.count()).select_from(Annotation)),
            "favorites": session.scalar(select(func.count()).select_from(FavoriteSentence)),
        }
    finally:
        generator.close()
    assert counts == {"annotations": 1, "favorites": 1}
