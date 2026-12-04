"""Notebook API behaviour."""

from tests.conftest import SENSE_KEY

ARTICLE_UID = "9a0d6a1e-6a2c-5b8e-8f3a-2f6f2a1b4c10"


def keep(client, **overrides) -> dict:
    payload = {
        "sense_key": SENSE_KEY,
        "article_id": ARTICLE_UID,
        "article_ref": 7,
        "source_title": "What the Tide Leaves Behind",
        "context": "She had to address the problem before sunrise.",
    }
    payload.update(overrides)
    response = client.post("/api/v1/vocabulary", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def test_keeping_a_word_returns_a_notebook_entry(client) -> None:
    entry = keep(client)

    assert entry["term"] == "address"
    assert entry["definition"]
    assert entry["level"] == 0
    assert entry["level_label"] == "完整释义"
    assert entry["due"] is True
    assert entry["source"] == "What the Tide Leaves Behind"
    assert entry["review_count"] == 0


def test_keeping_the_same_sense_twice_does_not_duplicate_it(client) -> None:
    first = keep(client)
    second = keep(client)

    assert first["card_id"] == second["card_id"]
    page = client.get("/api/v1/vocabulary").json()
    assert page["total"] == 1


def test_the_list_reports_its_sources_for_the_filter(client) -> None:
    keep(client)

    page = client.get("/api/v1/vocabulary").json()

    assert page["sources"] == ["What the Tide Leaves Behind"]
    assert page["items"][0]["context"].startswith("She had to address")


def test_searching_matches_the_original_sentence(client) -> None:
    keep(client)

    assert client.get("/api/v1/vocabulary", params={"q": "before sunrise"}).json()["total"] == 1
    assert client.get("/api/v1/vocabulary", params={"q": "unrelated"}).json()["total"] == 0


def test_the_due_filter_clears_once_the_word_has_been_reviewed(client) -> None:
    entry = keep(client)
    assert client.get("/api/v1/vocabulary", params={"scope": "due"}).json()["total"] == 1

    queued = client.get("/api/v1/review/queue").json()["items"][0]
    client.post(f"/api/v1/review/{queued['card_id']}/grade", json={"rating": 3})

    assert client.get("/api/v1/vocabulary", params={"scope": "due"}).json()["total"] == 0
    assert entry["word_sense_id"] == queued["word_sense_id"]


def test_a_mastered_word_leaves_the_learning_filter(client) -> None:
    entry = keep(client)

    client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": entry["word_sense_id"], "event_type": "manual_override", "value": 0.95},
    )

    assert client.get("/api/v1/vocabulary", params={"scope": "mastered"}).json()["total"] == 1
    assert client.get("/api/v1/vocabulary", params={"scope": "learning"}).json()["total"] == 0


def test_dropping_a_word_keeps_the_mastery_history(client) -> None:
    entry = keep(client)

    removed = client.delete(f"/api/v1/vocabulary/{entry['word_sense_id']}")
    assert removed.json() == {"removed": True}
    assert client.get("/api/v1/vocabulary").json()["total"] == 0

    mastery = client.get(f"/api/v1/mastery/{entry['word_sense_id']}")
    assert mastery.status_code == 200


def test_an_unknown_sense_key_is_rejected(client) -> None:
    response = client.post("/api/v1/vocabulary", json={"sense_key": "nope#v#nothing"})

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "sense_key_unknown"


def test_a_missing_identifier_is_rejected(client) -> None:
    response = client.post("/api/v1/vocabulary", json={})

    assert response.status_code == 422


def test_the_header_counts_ignore_the_active_filter(client) -> None:
    keep(client)
    client.post("/api/v1/vocabulary", json={"term": "harbour", "definition": "港口"})

    filtered = client.get("/api/v1/vocabulary", params={"scope": "due", "q": "address"}).json()

    assert filtered["total"] == 1
    assert filtered["counts"] == {"all": 2, "learning": 2, "mastered": 0, "due": 2}


def test_a_word_the_dictionary_lacks_can_be_kept_with_the_learners_own_definition(client) -> None:
    entry = client.post(
        "/api/v1/vocabulary",
        json={
            "term": "harbour",
            "definition": "港口；避风处",
            "context": "The harbour emptied before the storm.",
        },
    ).json()

    assert entry["term"] == "harbour"
    assert entry["definition"] == "港口；避风处"
    assert entry["level"] == 0


def test_the_same_own_definition_reuses_one_sense(client) -> None:
    first = client.post(
        "/api/v1/vocabulary", json={"term": "harbour", "definition": "港口；避风处"}
    ).json()
    second = client.post(
        "/api/v1/vocabulary", json={"term": "harbours", "definition": "港口；避风处"}
    ).json()

    assert first["word_sense_id"] == second["word_sense_id"]


def test_resolve_reports_whether_the_word_is_already_kept(client) -> None:
    sentence = "She had to address the problem before sunrise."

    before = client.post(
        "/api/v1/lexicon/resolve", json={"sentence": sentence, "surface": "address"}
    ).json()
    assert before["kept"] is False
    assert before["word_sense_id"] is None

    client.post("/api/v1/vocabulary", json={"sense_key": before["chosen_sense_key"]})

    after = client.post(
        "/api/v1/lexicon/resolve", json={"sentence": sentence, "surface": "address"}
    ).json()
    assert after["kept"] is True
    assert after["word_sense_id"] is not None


def test_source_filter_is_part_of_notebook_pagination(client) -> None:
    keep(client, source_title="Source A")
    keep(client, sense_key="bank#n#riverside", source_title="Source B")

    first_page = client.get("/api/v1/vocabulary", params={"limit": 1}).json()
    assert first_page["total"] == 2
    assert len(first_page["items"]) == 1

    filtered = client.get("/api/v1/vocabulary", params={"source": "Source B"}).json()
    assert filtered["total"] == 1
    assert [item["source"] for item in filtered["items"]] == ["Source B"]

    missing = client.get("/api/v1/vocabulary", params={"source": "Unknown"}).json()
    assert missing["total"] == 0
    assert missing["items"] == []
