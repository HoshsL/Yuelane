from tests.ids import ARTICLE_1, ARTICLE_2, SENTENCE_1, SENTENCE_2, SENTENCE_3


def _index(client, items):
    return client.post("/api/v1/echo/sentences", json={"items": items})


def _sentence(article_id: str, sentence_id: str, text: str, difficulty: float = 50.0) -> dict:
    return {
        "article_id": article_id,
        "sentence_id": sentence_id,
        "text": text,
        "difficulty_score": difficulty,
    }


def test_index_reports_the_number_of_sentences(client) -> None:
    response = _index(
        client,
        [
            _sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly."),
            _sentence(ARTICLE_1, SENTENCE_2, "Write your postal address on the form."),
        ],
    )

    assert response.status_code == 201
    assert response.json()["indexed"] == 2


def test_reindexing_the_same_sentence_is_idempotent(client) -> None:
    _index(client, [_sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly.")])
    _index(client, [_sentence(ARTICLE_1, SENTENCE_1, "We must address the issue quickly.")])

    assert client.get(f"/api/v1/articles/{ARTICLE_1}/tide-map").status_code == 200


def test_only_sentences_with_the_same_sense_are_offered(client, stored_sense) -> None:
    _index(
        client,
        [
            _sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly."),
            _sentence(ARTICLE_1, SENTENCE_2, "Write your postal address on the form."),
            _sentence(ARTICLE_1, SENTENCE_3, "The address was noted."),
        ],
    )

    response = client.get(
        "/api/v1/echo/candidates", params={"word_sense_id": stored_sense}
    )

    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert len(candidates) == 1
    assert candidates[0]["sentence_id"] == SENTENCE_1
    assert candidates[0]["confidence"] >= 0.5


def test_candidates_are_ranked_by_score(client, stored_sense) -> None:
    _index(
        client,
        [
            _sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly.", 50.0),
            _sentence(ARTICLE_2, SENTENCE_1, "Leaders must address the crisis and the concern today.", 50.0),
        ],
    )

    candidates = client.get(
        "/api/v1/echo/candidates", params={"word_sense_id": stored_sense}
    ).json()["candidates"]

    assert candidates[0]["score"] >= candidates[1]["score"]


def test_candidates_prefer_profile_goal_topic(client, stored_sense):
    client.patch("/api/v1/users/me", json={"survey": {"goal": "读懂专业资料"}, "onboarded": True}).raise_for_status()
    for topic in ("science", "culture"):
        response = client.post("/api/v1/articles", json={
            "title": topic, "topic": topic,
            "text": "Leaders must address the problem quickly. This report explains the wider context.",
        })
        assert response.status_code == 201
    results = client.get("/api/v1/echo/candidates", params={"word_sense_id": stored_sense}).json()["candidates"]
    assert len(results) == 2
    assert results[0]["score"] > results[1]["score"]
    assert "主题符合" in results[0]["reason"]


def test_seen_sentence_is_not_offered_again(client, stored_sense) -> None:
    _index(client, [_sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly.")])
    candidate = client.get(
        "/api/v1/echo/candidates", params={"word_sense_id": stored_sense}
    ).json()["candidates"][0]

    client.post(
        "/api/v1/echo/attempts",
        json={
            "word_sense_id": stored_sense,
            "sentence_ref": candidate["sentence_ref"],
            "correct": True,
        },
    )

    remaining = client.get(
        "/api/v1/echo/candidates", params={"word_sense_id": stored_sense}
    ).json()["candidates"]
    assert remaining == []


def test_attempt_updates_mastery_and_level(client, stored_sense) -> None:
    _index(client, [_sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly.")])
    candidate = client.get(
        "/api/v1/echo/candidates", params={"word_sense_id": stored_sense}
    ).json()["candidates"][0]

    response = client.post(
        "/api/v1/echo/attempts",
        json={
            "word_sense_id": stored_sense,
            "sentence_ref": candidate["sentence_ref"],
            "correct": True,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["mastery"] == 0.15
    assert body["level"] == 0
    assert "transfer_correct" in body["reason"]


def test_unknown_sense_returns_not_found(client) -> None:
    response = client.get("/api/v1/echo/candidates", params={"word_sense_id": 9999})

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "word_sense_not_found"


def test_difficulty_target_affects_the_score(client, stored_sense) -> None:
    _index(
        client,
        [
            _sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly.", 20.0),
            _sentence(ARTICLE_2, SENTENCE_1, "We must address the issue quickly.", 80.0),
        ],
    )

    near_easy = client.get(
        "/api/v1/echo/candidates",
        params={"word_sense_id": stored_sense, "target_difficulty": 20},
    ).json()["candidates"]
    near_hard = client.get(
        "/api/v1/echo/candidates",
        params={"word_sense_id": stored_sense, "target_difficulty": 80},
    ).json()["candidates"]

    assert near_easy[0]["difficulty_score"] == 20.0
    assert near_hard[0]["difficulty_score"] == 80.0


def test_batch_with_unknown_sense_returns_partial_results(client, stored_sense) -> None:
    _index(client, [_sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly.")])

    response = client.get(
        "/api/v1/echo/candidates/batch",
        params={"word_sense_ids": [stored_sense, 9999]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["requested"] == 2
    assert body["covered"] == 1
    assert body["missing"] == [9999]
    assert body["items"][0]["word_sense_id"] == stored_sense


def test_batch_returns_items_for_each_known_sense(client, stored_sense) -> None:
    _index(client, [_sentence(ARTICLE_1, SENTENCE_1, "We must address the problem quickly.")])

    response = client.get(
        "/api/v1/echo/candidates/batch", params={"word_sense_ids": [stored_sense]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["requested"] == 1
    assert body["covered"] == 1
    assert body["items"][0]["word_sense_id"] == stored_sense
    assert len(body["items"][0]["candidates"]) == 1


def test_batch_without_ids_is_rejected(client) -> None:
    response = client.get("/api/v1/echo/candidates/batch")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "word_sense_ids_missing"
