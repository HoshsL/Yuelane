def test_event_returns_the_reason_for_the_new_level(client, stored_sense) -> None:
    response = client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": stored_sense, "event_type": "lookup_miss"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["word_sense_id"] == stored_sense
    assert body["mastery"] == 0.0
    assert body["level"] == 0
    assert body["changed"] is False
    assert "lookup_miss" in body["reason"]


def test_manual_override_moves_the_level_immediately(client, stored_sense) -> None:
    response = client.post(
        "/api/v1/mastery/events",
        json={
            "word_sense_id": stored_sense,
            "event_type": "manual_override",
            "value": 0.64,
        },
    )

    body = response.json()
    assert body["level"] == 2
    assert body["level_label"] == "轻量标记"
    assert body["changed"] is True


def test_manual_override_without_value_has_a_specific_error(client, stored_sense) -> None:
    response = client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": stored_sense, "event_type": "manual_override"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "manual_value_required"


def test_second_event_reads_back_naive_sqlite_timestamp_for_cooldown(client, stored_sense) -> None:
    first = client.post(
        "/api/v1/mastery/events",
        json={
            "word_sense_id": stored_sense,
            "event_type": "manual_override",
            "value": 0.35,
        },
    )
    assert first.status_code == 200

    second = client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": stored_sense, "event_type": "lookup_miss"},
    )

    assert second.status_code == 200
    assert second.json()["changed"] is False
    assert "24 小时" in second.json()["reason"]


def test_unknown_event_type_is_rejected(client, stored_sense) -> None:
    response = client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": stored_sense, "event_type": "teleport"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "event_type_unknown"


def test_event_for_missing_sense_returns_not_found(client) -> None:
    response = client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": 4242, "event_type": "lookup_miss"},
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "word_sense_not_found"


def test_current_state_can_be_read_back(client, stored_sense) -> None:
    client.post(
        "/api/v1/mastery/events",
        json={"word_sense_id": stored_sense, "event_type": "review_pass"},
    )

    response = client.get(f"/api/v1/mastery/{stored_sense}")

    assert response.status_code == 200
    body = response.json()
    assert body["mastery"] == 0.1
    assert body["level"] == 0
    assert body["state"] == "learning"


def test_low_confidence_event_does_not_move_mastery(client, stored_sense) -> None:
    client.post(
        "/api/v1/mastery/events",
        json={
            "word_sense_id": stored_sense,
            "event_type": "transfer_correct",
            "confidence": 0.3,
        },
    )

    body = client.get(f"/api/v1/mastery/{stored_sense}").json()

    assert body["mastery"] == 0.0
