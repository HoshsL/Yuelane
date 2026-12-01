"""Paragraph-level sense marks for the reader."""

TEXT = (
    "She had to address the problem before sunrise. The harbour was still quiet.\n\n"
    "By noon the water began to ebb, and the light changed."
)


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


def test_marks_are_positioned_inside_their_paragraph(client) -> None:
    article = import_article(client)
    opened = open_article(client, article["id"])

    body = client.get(f"/api/v1/articles/{article['id']}/marks").json()

    assert body["article_id"] == opened["uid"]
    assert body["marks"], "the seed dictionary should have marked 'address'"
    mark = next(item for item in body["marks"] if item["lemma"] == "address")
    paragraph = opened["paragraphs"][mark["paragraph_index"]]["text"]
    assert paragraph[mark["start"]:mark["end"]] == mark["surface"] == "address"


def test_a_new_sense_starts_at_full_gloss(client) -> None:
    article = import_article(client)
    open_article(client, article["id"])

    mark = next(
        item for item in client.get(f"/api/v1/articles/{article['id']}/marks").json()["marks"]
        if item["lemma"] == "address"
    )

    assert mark["level"] == 0
    assert mark["level_label"] == "完整释义"
    assert mark["hint"]
    assert mark["kept"] is False


def test_marks_follow_the_assistance_level(client) -> None:
    article = import_article(client)
    open_article(client, article["id"])
    mark = next(
        item for item in client.get(f"/api/v1/articles/{article['id']}/marks").json()["marks"]
        if item["lemma"] == "address"
    )

    client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": mark["word_sense_id"], "event_type": "manual_override", "value": 0.95},
    )

    faded = next(
        item for item in client.get(f"/api/v1/articles/{article['id']}/marks").json()["marks"]
        if item["lemma"] == "address"
    )
    assert faded["level"] == 3
    assert faded["level_label"] == "无辅助"
    assert faded["hint"] is None


def test_keeping_a_sense_marks_it_as_kept(client) -> None:
    article = import_article(client)
    open_article(client, article["id"])
    mark = next(
        item for item in client.get(f"/api/v1/articles/{article['id']}/marks").json()["marks"]
        if item["lemma"] == "address"
    )

    client.post("/api/v1/vocabulary", json={"word_sense_id": mark["word_sense_id"]})

    kept = next(
        item for item in client.get(f"/api/v1/articles/{article['id']}/marks").json()["marks"]
        if item["lemma"] == "address"
    )
    assert kept["kept"] is True


def test_level_counts_cover_every_level(client) -> None:
    article = import_article(client)
    open_article(client, article["id"])

    counts = client.get(f"/api/v1/articles/{article['id']}/marks").json()["level_counts"]

    assert set(counts) == {"0", "1", "2", "3"}
    assert counts["0"] >= 1


def test_an_unknown_article_has_no_marks(client) -> None:
    response = client.get("/api/v1/articles/999/marks")

    assert response.status_code == 404
