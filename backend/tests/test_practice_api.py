"""Server-graded practice follows the learner across reading, feedback and retests."""

from datetime import timedelta

from app.core.time import utcnow
from app.services import practice

BASE = "/api/v1"
PRACTICE = BASE + "/practice"


def add_article(client, title, text):
    return client.post(BASE + "/articles", json={"title": title, "text": text}).raise_for_status().json()


def start(client, kind):
    return client.post(PRACTICE + "/sessions", json={"kind": kind}).raise_for_status().json()


def send(client, exercise, *choices, **kwargs):
    return client.post(
        f"{PRACTICE}/sessions/{exercise['id']}/answers", json={"selections": choices}, **kwargs,
    )


def test_factual_reading_records_source_evidence_once(client):
    assert start(client, "reading") is None
    add_article(client, "A harbour note",
                "The harbour team hired 18 new workers for the survey. "
                "At the old lighthouse the volunteers logged 42 species of seabird.")
    exercise = start(client, "reading")
    assert exercise["reading"]["title"] == "A harbour note"
    assert start(client, "reading")["id"] == exercise["id"]
    first, second = exercise["questions"]
    assert set(first) == {"prompt", "context", "options"}
    selections = (first["options"].index("18"), second["options"].index("42"))
    assert send(client, exercise, len(first["options"]), 0).status_code == 422
    other = client.post(BASE + "/users", json={"name": "Other reader"}).json()
    headers = {"X-Yuelane-User": str(other["id"])}
    assert send(client, exercise, *selections, headers=headers).status_code == 404

    result = send(client, exercise, *selections).raise_for_status().json()
    assert result["correct"] == result["total"] == 2
    assert "18 new workers" in result["feedback"][0]["evidence"]
    assert send(client, exercise, 0, 0).raise_for_status().json() == result
    assert start(client, "reading") is None
    assert len(client.get(PRACTICE + "/history").json()) == 1
    assert client.get(PRACTICE + "/history", headers=headers).json() == []


def test_reading_can_use_explicit_reasons_without_numerical_facts(client):
    add_article(client, "The shoreline", (
        "The small boats could not enter because the harbour gates were closed. "
        "The volunteers returned to shore because the evening weather was worsening."
    ))
    exercise = start(client, "reading")
    first, second = exercise["questions"]
    assert first["context"].endswith("because […]")
    answers = (first["options"].index("the harbour gates were closed"),
               second["options"].index("the evening weather was worsening"))
    assert send(client, exercise, *answers).raise_for_status().json()["correct"] == 2


def test_reading_checks_older_unread_articles_for_usable_evidence(client):
    add_article(client, "Older harbour report",
                "At the harbour the crew found 18 empty barrels. "
                "At the station the surveyors met 42 local residents.")
    for index in range(44):
        add_article(client, f"Recent notice {index}", "A short notice.")

    assert start(client, "reading")["reading"]["title"] == "Older harbour report"


def test_transfer_excludes_reprinted_contexts_and_known_reading_passages(client):
    original = add_article(client, "The lesson", "We must address the problem today.")
    word = client.post(BASE + "/vocabulary", json={
        "sense_key": "address#v#deal_with", "article_id": original["uid"],
        "context": "We must address the problem today.",
    }).raise_for_status().json()
    add_article(client, "First printing", "We must address the crisis before noon.")

    exercise = start(client, "transfer")
    first = exercise["questions"][0]
    send(client, exercise, first["options"].index(word["definition"])).raise_for_status()
    add_article(client, "Reprint", "We must address the CRISIS before noon.")
    add_article(client, "Reading practice",
                "We must address the challenge before noon. "
                "At the harbour the crew found 18 empty barrels. "
                "At the station the surveyors met 42 local residents.")
    assert start(client, "reading")["reading"]["title"] == "Reading practice"

    assert start(client, "transfer") is None


def test_verified_context_and_delayed_retests_update_same_sense(client, monkeypatch):
    initial = utcnow()
    monkeypatch.setattr(practice, "utcnow", lambda: initial)
    first = add_article(client, "First", "We must address the problem today.")
    word = client.post(BASE + "/vocabulary", json={
        "sense_key": "address#v#deal_with", "article_id": first["uid"],
        "context": "We must address the problem today.",
    }).raise_for_status().json()
    for source, cue in enumerate(("issue", "challenge", "crisis", "question"), start=1):
        add_article(client, f"New source {source}", f"We must address the {cue} before noon.")
    prior = add_article(client, "Old source", "We must address the concern before sunrise.")
    client.put(f"{BASE}/articles/{prior['id']}/progress", json={
        "paragraph_index": 0, "paragraph_offset": 1, "fraction": 0.5,
    }).raise_for_status()
    assert start(client, "retention") is None

    seen_contexts = set()
    for days in (0, 1, 7, 30):
        monkeypatch.setattr(practice, "utcnow", lambda: initial + timedelta(days=days, minutes=1))
        exercise = start(client, "retention" if days else "transfer")
        assert exercise["interval_days"] == (days or None)
        question = exercise["questions"][0]
        assert question["context"] not in seen_contexts
        assert "concern" not in question["context"] and "problem" not in question["context"]
        seen_contexts.add(question["context"])
        correct = question["options"].index(word["definition"])
        graded = send(client, exercise, correct).raise_for_status().json()
        assert graded["correct"] == 1
        assert send(client, exercise, 1 - correct).raise_for_status().json() == graded

    assert start(client, "retention") is None
    assert len(client.get(PRACTICE + "/history").json()) == 4
    state = client.get(f"{BASE}/mastery/{word['word_sense_id']}").json()
    assert state["mastery"] > 0.5
