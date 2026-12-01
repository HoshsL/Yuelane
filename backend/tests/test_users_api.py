"""Local profiles and data isolation."""

from tests.conftest import SENSE_KEY


def test_default_profile_exists_on_a_fresh_database(client) -> None:
    users = client.get("/api/v1/users").json()

    assert [user["name"] for user in users] == ["本机用户"]
    me = client.get("/api/v1/users/me").json()
    assert me["profile"]["name"] == "本机用户"
    assert me["profile"]["onboarded_at"] is None


def test_a_profile_can_be_created_and_selected(client) -> None:
    created = client.post("/api/v1/users", json={"name": "小陈"})
    assert created.status_code == 201

    headers = {"X-Yuelane-User": str(created.json()["id"])}
    me = client.get("/api/v1/users/me", headers=headers).json()

    assert me["profile"]["name"] == "小陈"


def test_an_unknown_profile_is_rejected(client) -> None:
    response = client.get("/api/v1/users/me", headers={"X-Yuelane-User": "999"})

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "user_not_found"


def test_profiles_do_not_share_a_notebook(client) -> None:
    client.post("/api/v1/vocabulary", json={"sense_key": SENSE_KEY})
    assert client.get("/api/v1/vocabulary").json()["total"] == 1

    other = client.post("/api/v1/users", json={"name": "另一人"}).json()["id"]
    headers = {"X-Yuelane-User": str(other)}

    assert client.get("/api/v1/vocabulary", headers=headers).json()["total"] == 0
    assert client.get("/api/v1/review/queue", headers=headers).json()["total_cards"] == 0


def test_profiles_do_not_share_reading_progress(client) -> None:
    article = client.post(
        "/api/v1/articles", json={"title": "Test", "text": "A quiet harbour at dawn."}
    ).json()
    client.put(
        f"/api/v1/articles/{article['id']}/progress",
        json={"paragraph_index": 0, "paragraph_offset": 0.0, "fraction": 0.6},
    )
    assert client.get(f"/api/v1/articles/{article['id']}").json()["reading"]["fraction"] == 0.6

    other = client.post("/api/v1/users", json={"name": "另一人"}).json()["id"]
    headers = {"X-Yuelane-User": str(other)}

    assert client.get(f"/api/v1/articles/{article['id']}", headers=headers).json()["reading"]["fraction"] == 0


def test_onboarding_settings_are_saved_per_profile(client) -> None:
    response = client.patch(
        "/api/v1/users/me",
        json={
            "level_baseline": {"known": 8, "unknown": 4},
            "feeds": [{"url": "https://example.org/feed.xml", "source": "Example"}],
            "onboarded": True,
        },
    )

    body = response.json()
    assert body["profile"]["onboarded_at"]
    assert body["settings"]["level_baseline"]["known"] == 8
    assert [feed["source"] for feed in body["feeds"]] == ["Example"]
    assert body["feeds_from_profile"] is True


def test_the_default_profile_cannot_be_deleted(client) -> None:
    response = client.delete("/api/v1/users/1")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "default_user_immutable"


def test_deleting_a_profile_removes_its_private_data(client) -> None:
    other = client.post("/api/v1/users", json={"name": "临时"}).json()["id"]
    headers = {"X-Yuelane-User": str(other)}
    assert client.get("/api/v1/users/me", headers=headers).status_code == 200

    removed = client.delete(f"/api/v1/users/{other}")

    assert removed.json() == {"removed": True}
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401


def test_baseline_seeds_tidefade_levels(client) -> None:
    response = client.post(
        "/api/v1/users/me/baseline",
        json={
            "assessments": [
                {"sense_key": "address#v#deal_with", "level": 3},
                {"sense_key": "bank#n#riverside", "level": 0},
            ],
            "summary": {"known": 1, "partial": 0, "unknown": 1},
        },
    )

    assert response.json()["applied"] == 2
    mastery = client.get("/api/v1/mastery/1").json()
    assert mastery["level"] == 3
