from tests.ids import ARTICLE_1, SENTENCE_10, SENTENCE_11


def _annotate(client, sentences, *, persist: bool):
    return client.post(
        "/api/v1/lexicon/annotate",
        json={
            "article_id": ARTICLE_1,
            "sentences": sentences,
            "persist": persist,
        },
    )


def _annotation_for(body: dict, surface: str) -> dict:
    return next(item for item in body["annotations"] if item["surface"] == surface)


def test_words_the_dictionary_lacks_are_skipped(client) -> None:
    response = _annotate(
        client,
        [{"sentence_id": SENTENCE_10, "text": "We must zqxwv the problem."}],
        persist=False,
    )

    assert response.status_code == 200
    surfaces = [item["surface"] for item in response.json()["annotations"]]
    assert "zqxwv" not in surfaces
    assert "problem" in surfaces


def test_curated_senses_answer_before_the_broad_dictionary(client) -> None:
    response = _annotate(
        client,
        [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}],
        persist=False,
    )

    annotation = _annotation_for(response.json(), "address")
    assert annotation["sense_key"] == "address#v#deal_with"
    assert annotation["start_offset"] == 8
    assert annotation["end_offset"] == 15


def test_ambiguous_word_is_reported_without_a_sense(client) -> None:
    response = _annotate(
        client, [{"sentence_id": SENTENCE_11, "text": "The address was noted."}], persist=False
    )

    annotation = _annotation_for(response.json(), "address")
    assert annotation["ambiguous"] is True
    assert annotation["sense_key"] is None
    assert annotation["confidence"] == 0.0


def test_persist_stores_only_confident_occurrences(client) -> None:
    response = _annotate(
        client,
        [
            {"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."},
            {"sentence_id": SENTENCE_11, "text": "The address was noted."},
        ],
        persist=True,
    )

    assert response.json()["persisted"] >= 1
    marks = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"]
    assert marks
    assert all(mark["sense_key"] for mark in marks)
    # The ambiguous occurrence must not have become a learning record.
    assert not any(
        mark["sentence_id"] == SENTENCE_11 and mark["surface"] == "address" for mark in marks
    )


def test_without_persist_nothing_is_stored(client) -> None:
    _annotate(
        client, [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}], persist=False
    )

    assert client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"] == []


def test_annotation_is_idempotent_when_persisted_twice(client) -> None:
    payload = [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}]
    _annotate(client, payload, persist=True)
    first = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"]

    _annotate(client, payload, persist=True)
    second = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"]

    assert len(first) == len(second)


def test_reannotation_does_not_inflate_level_counts(client) -> None:
    payload = [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}]
    _annotate(client, payload, persist=True)
    before = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()

    _annotate(client, payload, persist=True)
    after = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()

    assert after["level_counts"] == before["level_counts"]
    assert sum(after["level_counts"].values()) == len(after["marks"])


def test_empty_batch_is_rejected(client) -> None:
    response = _annotate(client, [], persist=False)

    assert response.status_code == 422
