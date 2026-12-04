"""Daily goals and process metrics in the study report."""

from datetime import date


def test_profile_goals_are_persisted_and_returned(client):
    response = client.patch(
        "/api/v1/users/me",
        json={
            "goals": {
                "daily_minutes": 15,
                "daily_words": 3,
                "daily_articles": 2,
                "reminder_enabled": True,
                "reminder_time": "20:30",
            }
        },
    )
    assert response.status_code == 200
    goals = response.json()["goals"]
    assert goals["daily_minutes"] == 15
    assert goals["daily_articles"] == 2
    assert goals["reminder_time"] == "20:30"

    assert client.get("/api/v1/users/me").json()["goals"] == goals


def test_report_exposes_streak_density_speed_and_interruptions(client):
    article = client.post(
        "/api/v1/articles",
        json={
            "title": "Measured reading",
            "source": "Local",
            "topic": "science",
            "text": "We must address the problem before the tide turns. The answer is simple.",
        },
    ).json()
    kept = client.post(
        "/api/v1/vocabulary",
        json={"sense_key": "address#v#deal_with", "context": "address the problem"},
    ).json()
    today = date.today().isoformat()
    client.patch("/api/v1/users/me", json={
        "goals": {"daily_minutes": 1, "daily_words": 1, "daily_articles": 1}
    })

    assert client.post(
        "/api/v1/insights/reading-time",
        json={"article_ref": article["id"], "day": today, "seconds": 120},
    ).status_code == 204
    client.post(
        "/api/v1/mastery/events",
        json={
            "word_sense_id": kept["word_sense_id"],
            "event_type": "lookup_hit",
            "article_id": article["uid"],
        },
    )
    client.post(
        f"/api/v1/articles/{article['uid']}/paragraph-events",
        json={"paragraph_index": 0, "event_type": "paragraph_exit", "dwell_seconds": 900},
    )

    report = client.get("/api/v1/insights/report").json()
    assert report["goals"]["daily_minutes"] == 1
    assert report["streak_days"] >= 1
    assert report["goal_met_days"] >= 1
    assert report["lookup_density"] > 0
    assert report["reading_speed_trend"]
    assert report["reading_speed_trend"][-1]["wpm"] > 0
    today_stat = next(day for day in report["days"] if day["date"] == today)
    assert today_stat["lookups"] == 1
    assert today_stat["interruptions"] == 1
    assert today_stat["words_read"] > 0

    client.patch("/api/v1/users/me", json={"goals": {"daily_words": 100}})
    assert client.get("/api/v1/insights/report").json()["goal_met_days"] == 0
