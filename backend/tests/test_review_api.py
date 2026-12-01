"""Review queue and grading behaviour."""

from datetime import timedelta

from tests.conftest import SENSE_KEY


def keep_and_queue(client) -> dict:
    client.post(
        "/api/v1/vocabulary",
        json={"sense_key": SENSE_KEY, "article_ref": 3, "source_title": "A Room for Other Lives"},
    )
    queue = client.get("/api/v1/review/queue").json()
    return queue["items"][0]


def test_a_new_word_is_due_immediately(client) -> None:
    queue = client.get("/api/v1/review/queue").json()

    assert queue["items"] == []
    assert queue["due_total"] == 0

    card = keep_and_queue(client)
    assert card["state"] == "new"
    assert card["review_count"] == 0


def test_the_queue_previews_four_intervals(client) -> None:
    card = keep_and_queue(client)

    assert len(card["intervals"]) == 4
    assert card["intervals"][0].endswith("分钟")
    assert card["intervals"][3] != card["intervals"][2]


def test_grading_good_schedules_the_word_forward_and_records_it(client) -> None:
    card = keep_and_queue(client)

    graded = client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 3}).json()

    assert graded["state"] == "review"
    assert graded["interval_days"] >= 1
    assert graded["reason"]
    assert graded["mastery"] > 0
    assert client.get("/api/v1/review/queue").json()["due_total"] == 0


def test_a_failed_review_returns_the_word_to_relearning(client) -> None:
    card = keep_and_queue(client)
    client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 3})

    failed = client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 1}).json()

    assert failed["state"] == "relearning"
    assert failed["interval_days"] < 1
    assert "忘记" in failed["reason"]


def test_a_failed_review_lowers_mastery(client) -> None:
    card = keep_and_queue(client)
    passed = client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 3}).json()

    failed = client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 1}).json()

    assert failed["mastery"] < passed["mastery"]
    assert failed["level"] <= passed["level"]


def test_grading_an_unknown_card_is_a_not_found(client) -> None:
    response = client.post("/api/v1/review/999/grade", json={"rating": 3})

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "review_card_not_found"


def test_a_rating_outside_the_scale_is_rejected(client) -> None:
    card = keep_and_queue(client)

    assert client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 0}).status_code == 422
    assert client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 5}).status_code == 422


def test_the_forecast_covers_thirty_days(client) -> None:
    card = keep_and_queue(client)
    graded = client.post(f"/api/v1/review/{card['card_id']}/grade", json={"rating": 3}).json()

    forecast = client.get("/api/v1/review/forecast").json()

    assert len(forecast["days"]) == 30
    assert forecast["due_today"] == 0
    assert timedelta(days=graded["interval_days"]) <= timedelta(days=30)
    assert sum(forecast["days"]) == 1
