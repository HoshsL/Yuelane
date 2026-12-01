def _event(client, article_id, paragraph_id, event_type, **extra):
    payload = {"paragraph_id": paragraph_id, "event_type": event_type, **extra}
    return client.post(f"/api/v1/articles/{article_id}/paragraph-events", json=payload)


def test_empty_article_yields_no_paragraphs(client) -> None:
    response = client.get("/api/v1/articles/99/tide-map")

    assert response.status_code == 200
    body = response.json()
    assert body["paragraphs"] == []
    assert body["excluded_dwells"] == 0


def test_behaviour_is_counted_per_paragraph(client) -> None:
    _event(client, 1, 10, "lookup")
    _event(client, 1, 10, "lookup")
    _event(client, 1, 10, "explain_request")
    _event(client, 1, 10, "repeat_read")
    _event(client, 1, 10, "paragraph_exit", dwell_seconds=60.0)

    paragraph = client.get("/api/v1/articles/1/tide-map").json()["paragraphs"][0]

    assert paragraph["paragraph_id"] == 10
    assert paragraph["lookups"] == 2
    assert paragraph["explain_requests"] == 1
    assert paragraph["repeat_reads"] == 1
    assert paragraph["dwell_seconds"] == 60.0


def test_implausible_dwell_is_excluded(client) -> None:
    _event(client, 1, 20, "paragraph_exit", dwell_seconds=1.0)
    _event(client, 1, 20, "paragraph_exit", dwell_seconds=900.0)
    _event(client, 1, 20, "paragraph_exit", dwell_seconds=45.0)

    body = client.get("/api/v1/articles/1/tide-map").json()

    assert body["paragraphs"][0]["dwell_seconds"] == 45.0
    assert body["paragraphs"][0]["excluded_dwells"] == 2
    assert body["excluded_dwells"] == 2


def test_more_lookups_produce_a_higher_signal(client) -> None:
    for _ in range(4):
        _event(client, 2, 1, "lookup")
    _event(client, 2, 2, "lookup")

    paragraphs = client.get("/api/v1/articles/2/tide-map").json()["paragraphs"]

    assert paragraphs[0]["paragraph_id"] == 1
    assert paragraphs[0]["difficulty_signal"] > paragraphs[1]["difficulty_signal"]


def test_signal_never_exceeds_one(client) -> None:
    for _ in range(20):
        _event(client, 3, 5, "lookup")
        _event(client, 3, 5, "explain_request")
        _event(client, 3, 5, "repeat_read")

    signal = client.get("/api/v1/articles/3/tide-map").json()["paragraphs"][0]

    assert signal["difficulty_signal"] <= 1.0
    assert signal["evidence"]["lookup"] == 1.0


def test_looked_up_senses_are_reported(client, stored_sense) -> None:
    _event(client, 4, 7, "lookup", word_sense_id=stored_sense)

    paragraph = client.get("/api/v1/articles/4/tide-map").json()["paragraphs"][0]

    assert paragraph["top_senses"][0]["word_sense_id"] == stored_sense
    assert paragraph["top_senses"][0]["lemma"] == "address"
    assert paragraph["top_senses"][0]["count"] == 1


def test_unknown_event_type_is_rejected(client) -> None:
    response = _event(client, 1, 1, "teleport")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "paragraph_event_unknown"


def test_exit_without_dwell_is_rejected(client) -> None:
    response = _event(client, 1, 1, "paragraph_exit")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "dwell_missing"
