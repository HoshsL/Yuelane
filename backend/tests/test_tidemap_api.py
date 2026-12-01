from tests.ids import (
    ARTICLE_1,
    ARTICLE_2,
    ARTICLE_3,
    ARTICLE_4,
    MISSING_ARTICLE,
    PARAGRAPH_1,
    PARAGRAPH_2,
    PARAGRAPH_5,
    PARAGRAPH_7,
    PARAGRAPH_10,
    PARAGRAPH_20,
)


def _event(client, article_id, paragraph_id, event_type, **extra):
    payload = {"paragraph_id": paragraph_id, "event_type": event_type, **extra}
    return client.post(f"/api/v1/articles/{article_id}/paragraph-events", json=payload)


def test_empty_article_yields_no_paragraphs(client) -> None:
    response = client.get(f"/api/v1/articles/{MISSING_ARTICLE}/tide-map")

    assert response.status_code == 200
    body = response.json()
    assert body["paragraphs"] == []
    assert body["excluded_dwells"] == 0


def test_behaviour_is_counted_per_paragraph(client) -> None:
    _event(client, ARTICLE_1, PARAGRAPH_10, "lookup")
    _event(client, ARTICLE_1, PARAGRAPH_10, "lookup")
    _event(client, ARTICLE_1, PARAGRAPH_10, "explain_request")
    _event(client, ARTICLE_1, PARAGRAPH_10, "repeat_read")
    _event(client, ARTICLE_1, PARAGRAPH_10, "paragraph_exit", dwell_seconds=60.0)

    paragraph = client.get(f"/api/v1/articles/{ARTICLE_1}/tide-map").json()["paragraphs"][0]

    assert paragraph["paragraph_id"] == PARAGRAPH_10
    assert paragraph["lookups"] == 2
    assert paragraph["explain_requests"] == 1
    assert paragraph["repeat_reads"] == 1
    assert paragraph["dwell_seconds"] == 60.0


def test_implausible_dwell_is_excluded(client) -> None:
    _event(client, ARTICLE_1, PARAGRAPH_20, "paragraph_exit", dwell_seconds=1.0)
    _event(client, ARTICLE_1, PARAGRAPH_20, "paragraph_exit", dwell_seconds=900.0)
    _event(client, ARTICLE_1, PARAGRAPH_20, "paragraph_exit", dwell_seconds=45.0)

    body = client.get(f"/api/v1/articles/{ARTICLE_1}/tide-map").json()

    assert body["paragraphs"][0]["dwell_seconds"] == 45.0
    assert body["paragraphs"][0]["excluded_dwells"] == 2
    assert body["excluded_dwells"] == 2


def test_more_lookups_produce_a_higher_signal(client) -> None:
    for _ in range(4):
        _event(client, ARTICLE_2, PARAGRAPH_1, "lookup")
    _event(client, ARTICLE_2, PARAGRAPH_2, "lookup")

    paragraphs = client.get(f"/api/v1/articles/{ARTICLE_2}/tide-map").json()["paragraphs"]

    assert paragraphs[0]["paragraph_id"] == PARAGRAPH_1
    assert paragraphs[0]["difficulty_signal"] > paragraphs[1]["difficulty_signal"]


def test_signal_never_exceeds_one(client) -> None:
    for _ in range(20):
        _event(client, ARTICLE_3, PARAGRAPH_5, "lookup")
        _event(client, ARTICLE_3, PARAGRAPH_5, "explain_request")
        _event(client, ARTICLE_3, PARAGRAPH_5, "repeat_read")

    signal = client.get(f"/api/v1/articles/{ARTICLE_3}/tide-map").json()["paragraphs"][0]

    assert signal["difficulty_signal"] <= 1.0
    assert signal["evidence"]["lookup"] == 1.0


def test_looked_up_senses_are_reported(client, stored_sense) -> None:
    _event(client, ARTICLE_4, PARAGRAPH_7, "lookup", word_sense_id=stored_sense)

    paragraph = client.get(f"/api/v1/articles/{ARTICLE_4}/tide-map").json()["paragraphs"][0]

    assert paragraph["top_senses"][0]["word_sense_id"] == stored_sense
    assert paragraph["top_senses"][0]["lemma"] == "address"
    assert paragraph["top_senses"][0]["count"] == 1


def test_unknown_event_type_is_rejected(client) -> None:
    response = _event(client, ARTICLE_1, PARAGRAPH_1, "teleport")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "paragraph_event_unknown"


def test_exit_without_dwell_is_rejected(client) -> None:
    response = _event(client, ARTICLE_1, PARAGRAPH_1, "paragraph_exit")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "dwell_missing"
