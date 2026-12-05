"""Study report behaviour."""

from datetime import date, timedelta

from tests.conftest import SENSE_KEY
from app.api.v1 import insights

TODAY = date.today().isoformat()


def test_ai_summary_uses_recorded_evidence_and_requires_activity(client, monkeypatch):
    class Provider:
        configured = True

        def generate_json(self, _instructions, payload):
            assert payload["reading_minutes"] == 5
            return {"summary": "已开始阅读。", "suggestion": "继续保持。"}

    monkeypatch.setattr(insights, "get_ai_provider", lambda *_: Provider())
    assert client.post("/api/v1/insights/ai-summary", params={"today": TODAY}).status_code == 422
    client.post("/api/v1/insights/reading-time", json={"article_ref": 4, "day": TODAY, "seconds": 300}).raise_for_status()
    response = client.post("/api/v1/insights/ai-summary", params={"today": TODAY})
    assert response.status_code == 200
    assert response.json()["evidence"]["reading_minutes"] == 5


def report(client, **params) -> dict:
    response = client.get("/api/v1/insights/report", params={"today": TODAY, **params})
    assert response.status_code == 200, response.text
    return response.json()


def test_an_empty_database_still_produces_a_full_calendar(client) -> None:
    body = report(client)

    assert len(body["days"]) == 182
    assert body["days"][-1]["date"] == TODAY
    assert all(day["minutes"] == 0 for day in body["days"])
    assert body["articles"] == []
    assert body["due_today"] == 0
    assert not any(skill["has_sample"] for skill in body["skills"])


def test_reading_time_lands_on_the_reported_day(client) -> None:
    client.post(
        "/api/v1/insights/reading-time",
        json={"article_ref": 4, "day": TODAY, "seconds": 300},
    )

    body = report(client)

    assert body["days"][-1]["minutes"] == 5
    assert body["days"][-1]["article_ids"] == [4]


def test_reading_time_accumulates_within_a_day(client) -> None:
    for _ in range(3):
        client.post(
            "/api/v1/insights/reading-time",
            json={"article_ref": 4, "day": TODAY, "seconds": 120},
        )

    assert report(client)["days"][-1]["minutes"] == 6


def test_a_forgotten_tab_cannot_inflate_a_day(client) -> None:
    client.post(
        "/api/v1/insights/reading-time",
        json={"article_ref": 4, "day": TODAY, "seconds": 3600},
    )
    client.post(
        "/api/v1/insights/reading-time",
        json={"article_ref": 4, "day": TODAY, "seconds": 3600},
    )
    for _ in range(10):
        client.post(
            "/api/v1/insights/reading-time",
            json={"article_ref": 4, "day": TODAY, "seconds": 3600},
        )

    assert report(client)["days"][-1]["minutes"] == 480


def test_a_future_day_is_rejected(client) -> None:
    tomorrow = (date.today() + timedelta(days=3)).isoformat()

    response = client.post(
        "/api/v1/insights/reading-time",
        json={"article_ref": 4, "day": tomorrow, "seconds": 60},
    )

    assert response.status_code == 422


def test_keeping_a_word_shows_up_as_new_vocabulary_today(client) -> None:
    client.post("/api/v1/vocabulary", json={"sense_key": SENSE_KEY})

    body = report(client)

    assert body["days"][-1]["words"] == 1
    assert body["total_cards"] == 1
    vocabulary = next(skill for skill in body["skills"] if skill["label"] == "词汇广度")
    assert vocabulary["score"] == 0
    assert vocabulary["has_sample"] is True


def test_reviews_are_counted_and_retention_is_reported(client) -> None:
    client.post("/api/v1/vocabulary", json={"sense_key": SENSE_KEY})
    card = client.get("/api/v1/review/queue").json()["items"][0]
    client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 3})
    client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 1})

    body = report(client)

    assert body["days"][-1]["reviewed"] == 2
    assert body["days"][-1]["retained"] == 1
    retention = next(skill for skill in body["skills"] if skill["label"] == "记忆保持")
    assert retention["score"] == 50
    assert retention["has_sample"] is True


def test_every_ability_axis_explains_its_evidence(client) -> None:
    body = report(client)

    assert [skill["label"] for skill in body["skills"]] == [
        "词汇广度",
        "记忆保持",
        "阅读投入",
        "语境完整",
    ]
    assert all(skill["hint"] for skill in body["skills"])


def test_recent_articles_need_a_reading_position(client) -> None:
    created = client.post(
        "/api/v1/articles",
        json={"title": "The Slow Work of Street Trees", "source": "阅澜测试读本", "text": "A street grows slowly.\n\nIt needs soil."},
    ).json()
    assert report(client)["articles"] == []

    client.put(
        f"/api/v1/articles/{created['id']}/progress",
        json={"paragraph_index": 1, "paragraph_offset": 0.0, "fraction": 0.5},
    )

    articles = report(client)["articles"]
    assert [article["title"] for article in articles] == ["The Slow Work of Street Trees"]
    assert articles[0]["progress"] == 50
