from tests.ids import ARTICLE_1, SENTENCE_1, SENTENCE_10


SENSE_KEY = "address#v#deal_with"


def test_resolve_reports_the_chosen_sense(client) -> None:
    response = client.post(
        "/api/v1/lexicon/resolve",
        json={"sentence": "We must address the issue before Friday.", "surface": "address"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["chosen_sense_key"] == SENSE_KEY
    assert body["ambiguous"] is False
    assert len(body["candidates"]) == 2


def test_resolve_marks_ambiguity_without_guessing(client) -> None:
    response = client.post(
        "/api/v1/lexicon/resolve",
        json={"sentence": "The address was noted.", "surface": "address"},
    )

    body = response.json()
    assert body["ambiguous"] is True
    assert body["chosen_sense_key"] is None
    assert body["confidence"] == 0.0


def test_storing_the_same_occurrence_twice_is_idempotent(client, stored_sense) -> None:
    repeat = client.post(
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

    assert repeat.status_code == 201
    assert repeat.json()["word_sense_id"] == stored_sense


def test_unknown_sense_key_is_rejected(client) -> None:
    response = client.post(
        "/api/v1/lexicon/occurrences",
        json={
            "sense_key": "nonsense#x#nope",
            "article_id": ARTICLE_1,
            "sentence_id": SENTENCE_1,
            "surface": "nonsense",
            "start_offset": 0,
            "end_offset": 8,
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "sense_key_unknown"


def test_sense_marks_start_at_full_gloss(client, stored_sense) -> None:
    response = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks")

    assert response.status_code == 200
    body = response.json()
    assert len(body["marks"]) == 1
    mark = body["marks"][0]
    assert mark["word_sense_id"] == stored_sense
    assert mark["level"] == 0
    assert mark["level_label"] == "完整释义"
    assert mark["hint"] == "处理；应对"
    assert body["level_counts"]["0"] == 1


def test_sense_marks_reflect_a_level_change(client, stored_sense) -> None:
    client.post(
        "/api/v1/mastery/events",
        json={
            "word_sense_id": stored_sense,
            "event_type": "manual_override",
            "value": 0.95,
        },
    )

    mark = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"][0]

    assert mark["level"] == 3
    assert mark["level_label"] == "无辅助"
    assert mark["hint"] is None
    assert mark["state"] == "mastered"


def test_sense_detail_returns_the_lexeme(client, stored_sense) -> None:
    response = client.get(f"/api/v1/lexicon/senses/{stored_sense}")

    assert response.status_code == 200
    body = response.json()
    assert body["lemma"] == "address"
    assert body["sense_key"] == SENSE_KEY
    assert body["definition_zh"] == "处理；应对"


def test_missing_sense_returns_not_found(client) -> None:
    response = client.get("/api/v1/lexicon/senses/9999")

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "word_sense_not_found"


def test_entries_expose_dictionary_fields_without_placeholder_scores(client) -> None:
    response = client.get("/api/v1/lexicon/entries")

    assert response.status_code == 200
    entry = response.json()[0]
    assert entry["lemma"]
    assert "cues" in entry
    assert "hits" not in entry
    assert "confidence" not in entry
