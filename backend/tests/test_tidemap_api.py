"""TideMap behaviour: paragraph signals addressed by position."""

TEXT = (
    "The harbour emptied before the storm.\n\n"
    "She had to address the problem before sunrise, and the tide was already turning.\n\n"
    "By noon the water began to ebb, and the light changed."
)


def _article(client) -> dict:
    response = client.post(
        "/api/v1/articles",
        json={"title": "What the Tide Leaves Behind", "source": "测试读本", "text": TEXT},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _event(client, article_uid, paragraph_index, event_type, **extra):
    payload = {"paragraph_index": paragraph_index, "event_type": event_type, **extra}
    return client.post(f"/api/v1/articles/{article_uid}/paragraph-events", json=payload)


def _map(client, article_uid) -> dict:
    return client.get(f"/api/v1/articles/{article_uid}/tide-map").json()


def test_an_article_without_events_has_an_empty_map(client) -> None:
    article = _article(client)

    body = _map(client, article["uid"])

    assert body["paragraphs"] == []
    assert body["excluded_dwells"] == 0


def test_behaviour_is_counted_per_paragraph(client) -> None:
    article = _article(client)
    _event(client, article["uid"], 1, "lookup")
    _event(client, article["uid"], 1, "lookup")
    _event(client, article["uid"], 1, "explain_request")
    _event(client, article["uid"], 1, "repeat_read")
    _event(client, article["uid"], 1, "paragraph_exit", dwell_seconds=60.0)

    paragraph = _map(client, article["uid"])["paragraphs"][0]

    assert paragraph["paragraph_index"] == 1
    assert paragraph["lookups"] == 2
    assert paragraph["explain_requests"] == 1
    assert paragraph["repeat_reads"] == 1
    assert paragraph["dwell_seconds"] == 60.0


def test_implausible_dwell_is_excluded(client) -> None:
    article = _article(client)
    _event(client, article["uid"], 0, "paragraph_exit", dwell_seconds=1.0)
    _event(client, article["uid"], 0, "paragraph_exit", dwell_seconds=900.0)
    _event(client, article["uid"], 0, "paragraph_exit", dwell_seconds=45.0)

    body = _map(client, article["uid"])

    assert body["paragraphs"][0]["dwell_seconds"] == 45.0
    assert body["paragraphs"][0]["excluded_dwells"] == 2
    assert body["excluded_dwells"] == 2


def test_more_lookups_produce_a_higher_signal(client) -> None:
    article = _article(client)
    for _ in range(4):
        _event(client, article["uid"], 0, "lookup")
    _event(client, article["uid"], 1, "lookup")

    paragraphs = _map(client, article["uid"])["paragraphs"]

    assert paragraphs[0]["paragraph_index"] == 0
    assert paragraphs[0]["difficulty_signal"] > paragraphs[1]["difficulty_signal"]


def test_signal_never_exceeds_one(client) -> None:
    article = _article(client)
    for _ in range(20):
        _event(client, article["uid"], 2, "lookup")
        _event(client, article["uid"], 2, "explain_request")
        _event(client, article["uid"], 2, "repeat_read")

    signal = _map(client, article["uid"])["paragraphs"][0]

    assert signal["difficulty_signal"] <= 1.0
    assert signal["evidence"]["lookup"] == 1.0


def test_looked_up_senses_are_reported(client, stored_sense) -> None:
    article = _article(client)
    _event(client, article["uid"], 1, "lookup", word_sense_id=stored_sense)

    paragraph = _map(client, article["uid"])["paragraphs"][0]

    assert paragraph["top_senses"][0]["word_sense_id"] == stored_sense
    assert paragraph["top_senses"][0]["lemma"] == "address"
    assert paragraph["top_senses"][0]["count"] == 1


def test_unknown_event_type_is_rejected(client) -> None:
    article = _article(client)
    response = _event(client, article["uid"], 0, "teleport")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "paragraph_event_unknown"


def test_exit_without_dwell_is_rejected(client) -> None:
    article = _article(client)
    response = _event(client, article["uid"], 0, "paragraph_exit")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "dwell_missing"


def test_an_article_with_no_events_yet_is_not_an_error(client) -> None:
    """The module stores behaviour, not articles, so an unseen post is empty, not missing."""
    response = client.get("/api/v1/articles/9f5d0d5c-0000-4000-8000-000000000000/tide-map")

    assert response.status_code == 200
    assert response.json()["paragraphs"] == []
