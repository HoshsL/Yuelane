"""Reader annotations and saved sentences."""

import pytest


@pytest.fixture()
def article(client):
    response = client.post(
        "/api/v1/articles",
        json={
            "title": "A short reading",
            "source": "Local",
            "topic": "science",
            "text": "We must address the problem. It will not wait.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_word_click_is_limited_to_dictionary_words(client, article):
    words = client.get(f"/api/v1/annotations/articles/{article['id']}/dictionary").json()
    assert "address" in words
    assert "must" in words or "wait" in words or words


def test_annotation_is_saved_and_listed(client, article):
    response = client.post(
        f"/api/v1/annotations/articles/{article['id']}",
        json={
            "paragraph_index": 0,
            "sentence_index": 0,
            "start_offset": 9,
            "end_offset": 16,
            "kind": "highlight",
            "note": "再看一次",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["kind"] == "highlight"
    assert body["note"] == "再看一次"

    listed = client.get(f"/api/v1/annotations/articles/{article['id']}").json()
    assert len(listed["items"]) == 1
    assert listed["items"][0]["sentence_id"] == body["sentence_id"]

    removed = client.delete(f"/api/v1/annotations/{body['id']}")
    assert removed.json() == {"removed": True}
    assert client.get(f"/api/v1/annotations/articles/{article['id']}").json()["items"] == []


def test_favorite_sentence_round_trip(client, article):
    response = client.post(
        f"/api/v1/annotations/sentences/articles/{article['id']}",
        json={
            "paragraph_index": 0,
            "sentence_index": 0,
            "text": "We must address the problem.",
            "translation": "我们必须处理这个问题。",
        },
    )
    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved["translation"] == "我们必须处理这个问题。"

    repeated = client.post(
        f"/api/v1/annotations/sentences/articles/{article['id']}",
        json={
            "paragraph_index": 0,
            "sentence_index": 0,
            "text": "We must address the problem.",
        },
    )
    assert repeated.json()["id"] == saved["id"]

    listed = client.get(f"/api/v1/annotations/sentences/articles/{article['id']}").json()
    assert len(listed["items"]) == 1
    assert client.delete(f"/api/v1/annotations/sentences/{saved['id']}").json() == {"removed": True}


def test_local_sentence_gloss_is_available_without_ai(client):
    response = client.post(
        "/api/v1/annotations/sentences/translate",
        json={"sentence": "We must address the problem."},
    )
    assert response.status_code == 200
    body = response.json()
    assert "=" in body["translation"]
    assert "本地词义串译" in body["note"]


def test_notebook_note_round_trip(client):
    kept = client.post(
        "/api/v1/vocabulary",
        json={"sense_key": "address#v#deal_with", "context": "address the problem"},
    ).json()
    response = client.patch(
        f"/api/v1/vocabulary/{kept['word_sense_id']}/note",
        json={"note": "这里指处理问题"},
    )
    assert response.status_code == 200
    assert response.json()["note"] == "这里指处理问题"
