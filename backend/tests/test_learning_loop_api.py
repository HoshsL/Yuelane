"""Article lifecycle and review-card management."""

import pytest


@pytest.fixture()
def article(client):
    response = client.post(
        "/api/v1/articles",
        json={
            "title": "Lifecycle reading",
            "source": "Local",
            "topic": "science",
            "text": "A short paragraph for the library.",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_archive_hides_article_from_default_list(client, article):
    response = client.post(f"/api/v1/articles/{article['id']}/archive")
    assert response.status_code == 200
    assert response.json()["archived"] is True

    assert client.get("/api/v1/articles").json()["items"] == []
    archived = client.get("/api/v1/articles", params={"archived": "true"}).json()
    assert [item["id"] for item in archived["items"]] == [article["id"]]


def test_cleanup_read_archives_finished_articles(client, article):
    client.put(
        f"/api/v1/articles/{article['id']}/progress",
        json={"paragraph_index": 0, "paragraph_offset": 1, "fraction": 1},
    )
    result = client.delete("/api/v1/articles/cleanup-read")
    assert result.status_code == 200
    assert result.json() == {"archived": 1}
    assert client.get("/api/v1/articles").json()["items"] == []


def test_deleting_imported_article_removes_it_from_library(client, article):
    assert client.delete(f"/api/v1/articles/{article['id']}").json() == {"removed": True}
    assert client.get("/api/v1/articles").json()["items"] == []
    assert client.get(f"/api/v1/articles/{article['id']}").status_code == 404


@pytest.fixture()
def card(client):
    kept = client.post(
        "/api/v1/vocabulary",
        json={"sense_key": "address#v#deal_with", "context": "address the problem"},
    ).json()
    return kept


def test_suspend_removes_card_from_queue_then_resumes(client, card):
    card_id = card["card_id"]
    assert client.get("/api/v1/review/queue").json()["due_total"] == 1

    suspended = client.post(f"/api/v1/review/{card_id}/suspend")
    assert suspended.json()["suspended"] is True
    assert client.get("/api/v1/review/queue").json()["due_total"] == 0

    client.post(f"/api/v1/review/{card_id}/resume")
    assert client.get("/api/v1/review/queue").json()["due_total"] == 1


def test_defer_reset_and_manual_card_management(client, card):
    card_id = card["card_id"]
    deferred = client.post(f"/api/v1/review/{card_id}/defer", json={"days": 7})
    assert deferred.status_code == 200
    assert client.get("/api/v1/review/queue").json()["due_total"] == 0

    reset = client.post(f"/api/v1/review/{card_id}/reset").json()
    assert reset["state"] == "new"
    assert client.get("/api/v1/review/queue").json()["due_total"] == 1

    created = client.post(
        "/api/v1/review/cards",
        json={"word_sense_id": card["word_sense_id"], "context": "another context"},
    )
    assert created.status_code == 201
    assert created.json()["card_id"] == card_id

    assert client.delete(f"/api/v1/review/{card_id}").json() == {"removed": True}
    assert client.get("/api/v1/review/queue").json()["total_cards"] == 0
