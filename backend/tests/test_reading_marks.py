"""Paragraph-level marks for the reader."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services import reading_marks

TEXT = (
    "She had to address the problem before sunrise. The harbour was still quiet.\n\n"
    "By noon the water began to ebb, and the light changed."
)


def test_old_review_temporarily_restores_one_hint_without_changing_mastery(monkeypatch):
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    monkeypatch.setattr(reading_marks, "utcnow", lambda: now)
    reviewed = now - timedelta(days=60)
    mastery = SimpleNamespace(level=3, updated_at=reviewed)
    card = SimpleNamespace(last_review_at=reviewed, stability=5.0)
    level, reason = reading_marks._current_assistance(mastery, card)
    assert level == 2 and "FSRS" in reason
    assert mastery.level == 3
    mastery.updated_at = now
    assert reading_marks._current_assistance(mastery, card) == (3, None)


def import_article(client) -> dict:
    response = client.post(
        "/api/v1/articles",
        json={"title": "What the Tide Leaves Behind", "source": "测试读本", "text": TEXT},
    )
    assert response.status_code == 201, response.text
    return response.json()


def open_article(client, article_id: int) -> dict:
    response = client.get(f"/api/v1/articles/{article_id}")
    assert response.status_code == 200
    return response.json()


def marks(client, article_id: int) -> dict:
    return client.get(f"/api/v1/articles/{article_id}/marks").json()


def test_an_untouched_article_has_no_marks(client) -> None:
    article = import_article(client)
    open_article(client, article["id"])

    body = marks(client, article["id"])

    assert body["marks"] == []
    assert body["level_counts"] == {"0": 0, "1": 0, "2": 0, "3": 0}


def test_a_kept_word_is_marked_where_it_stands(client) -> None:
    article = import_article(client)
    opened = open_article(client, article["id"])
    client.post(
        "/api/v1/vocabulary",
        json={"sense_key": "address#v#deal_with", "article_ref": article["id"]},
    )

    body = marks(client, article["id"])

    assert body["article_id"] == opened["uid"]
    mark = next(item for item in body["marks"] if item["lemma"] == "address")
    paragraph = opened["paragraphs"][mark["paragraph_index"]]["text"]
    assert paragraph[mark["start"]:mark["end"]] == mark["surface"] == "address"
    assert mark["level"] == 0
    assert mark["level_label"] == "完整释义"
    assert mark["hint"]
    assert mark["kept"] is True


def test_a_word_is_marked_wherever_it_reappears(client) -> None:
    article = import_article(client)
    client.post("/api/v1/vocabulary", json={"sense_key": "address#v#deal_with"})
    client.post("/api/v1/vocabulary", json={"sense_key": "light#n#illumination"})

    body = marks(client, article["id"])

    lemmas = [item["lemma"] for item in body["marks"]]
    assert lemmas.count("address") == 1
    assert lemmas.count("light") == 1


def test_marks_follow_the_assistance_level(client) -> None:
    article = import_article(client)
    client.post("/api/v1/vocabulary", json={"sense_key": "address#v#deal_with"})
    mark = next(item for item in marks(client, article["id"])["marks"] if item["lemma"] == "address")

    client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": mark["word_sense_id"], "event_type": "manual_override", "value": 0.95},
    )

    faded = next(item for item in marks(client, article["id"])["marks"] if item["lemma"] == "address")
    assert faded["level"] == 3
    assert faded["level_label"] == "无辅助"
    assert faded["hint"] is None


def test_a_homograph_never_inherits_another_senses_fade(client) -> None:
    article = client.post("/api/v1/articles", json={
        "title": "Two meanings",
        "text": "We addressed the problem. Please confirm your postal address. The address changed.",
    }).json()
    stored = client.post("/api/v1/vocabulary", json={"sense_key": "address#v#deal_with"}).json()
    client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": stored["word_sense_id"], "event_type": "manual_override", "value": 0.95},
    ).raise_for_status()

    resolved, unfamiliar, ambiguous = marks(client, article["id"])["marks"]
    assert (resolved["sense_key"], resolved["level"]) == ("address#v#deal_with", 3)
    assert (unfamiliar["sense_key"], unfamiliar["level"]) == ("address#n#location", 0)
    assert unfamiliar["word_sense_id"] is None
    assert ambiguous["sense_key"] is None and ambiguous["hint"] is None


def test_a_word_the_dictionary_lacks_is_marked_once_kept(client) -> None:
    article = import_article(client)
    open_article(client, article["id"])
    client.post("/api/v1/vocabulary", json={"term": "harbour", "definition": "港口"})

    mark = next(item for item in marks(client, article["id"])["marks"] if item["lemma"] == "harbour")

    assert mark["surface"] == "harbour"
    assert mark["kept"] is True


def test_counts_match_the_marks(client) -> None:
    article = import_article(client)
    client.post("/api/v1/vocabulary", json={"sense_key": "address#v#deal_with"})
    client.post("/api/v1/vocabulary", json={"sense_key": "light#n#illumination"})

    body = marks(client, article["id"])

    assert sum(body["level_counts"].values()) == len(body["marks"])
    assert set(body["level_counts"]) == {"0", "1", "2", "3"}


def test_an_unknown_article_has_no_marks(client) -> None:
    response = client.get("/api/v1/articles/999/marks")

    assert response.status_code == 404
