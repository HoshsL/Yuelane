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


def test_only_dictionary_words_are_annotated(client) -> None:
    response = _annotate(
        client,
        [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}],
        persist=False,
    )

    assert response.status_code == 200
    annotations = response.json()["annotations"]
    assert [item["surface"] for item in annotations] == ["address"]
    assert annotations[0]["sense_key"] == "address#v#deal_with"
    assert annotations[0]["start_offset"] == 8
    assert annotations[0]["end_offset"] == 15


def test_ambiguous_word_is_reported_without_a_sense(client) -> None:
    response = _annotate(
        client, [{"sentence_id": SENTENCE_11, "text": "The address was noted."}], persist=False
    )

    annotation = response.json()["annotations"][0]
    assert annotation["ambiguous"] is True
    assert annotation["sense_key"] is None
    assert annotation["confidence"] == 0.0


def test_persist_stores_confident_occurrences(client) -> None:
    response = _annotate(
        client,
        [
            {"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."},
            {"sentence_id": SENTENCE_11, "text": "The address was noted."},
        ],
        persist=True,
    )

    assert response.json()["persisted"] == 1
    marks = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"]
    assert len(marks) == 1
    assert marks[0]["sentence_id"] == SENTENCE_10


def test_without_persist_nothing_is_stored(client) -> None:
    _annotate(
        client, [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}], persist=False
    )

    assert client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"] == []


def test_annotation_is_idempotent_when_persisted_twice(client) -> None:
    payload = [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}]
    _annotate(client, payload, persist=True)
    _annotate(client, payload, persist=True)

    marks = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["marks"]
    assert len(marks) == 1


def test_reannotation_does_not_inflate_level_counts(client) -> None:
    payload = [{"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."}]
    _annotate(client, payload, persist=True)
    before = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["level_counts"]

    _annotate(client, payload, persist=True)
    after = client.get(f"/api/v1/articles/{ARTICLE_1}/sense-marks").json()["level_counts"]

    assert after == before == {"0": 1, "1": 0, "2": 0, "3": 0}


def test_empty_batch_is_rejected(client) -> None:
    response = _annotate(client, [], persist=False)

    assert response.status_code == 422
