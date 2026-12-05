"""Hosted requests use verified identity and owner-scoped content."""

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.services.accounts import create_account

BASE = "/api/v1"
PASSWORD = "local-test-reader-passphrase"


def test_local_mode_keeps_open_profile_navigation(client):
    deployment = client.get(BASE + "/deployment").raise_for_status().json()
    assert deployment == {
        "authentication_required": False, "authenticated": False, "administration_enabled": False,
        "can_administer": False, "account": None,
    }
    assert client.get(BASE + "/users").raise_for_status().json()
    assert client.get(BASE + "/admin/accounts").status_code == 404


def test_hosted_session_controls_private_content_and_administration(client, monkeypatch):
    monkeypatch.setenv("YUELANE_AUTH_REQUIRED", "true")
    monkeypatch.setenv("YUELANE_SESSION_COOKIE_SECURE", "false")
    get_settings.cache_clear()
    connection = app.dependency_overrides[get_db]()
    try:
        admin_id = create_account(next(connection), handle="editor", password=PASSWORD, admin=True).user_id
    finally:
        connection.close()

    def login(handle):
        return client.post(BASE + "/auth/session", json={"handle": handle, "password": PASSWORD}).raise_for_status()

    before = client.get(BASE + "/deployment").raise_for_status().json()
    assert before["authentication_required"] and not before["authenticated"]
    assert client.get(BASE + "/articles", headers={"X-Yuelane-User": str(admin_id)}).status_code == 401
    assert client.get(BASE + "/admin/accounts").status_code == 401
    assert client.get(BASE + "/backups/personal", headers={"X-Yuelane-User": str(admin_id)}).status_code == 401
    assert client.post(BASE + "/auth/session", json={"handle": "editor", "password": "wrong"}).status_code == 401
    auth = login("editor")
    assert auth.json()["can_administer"]
    assert "HttpOnly" in auth.headers["set-cookie"] and "SameSite=strict" in auth.headers["set-cookie"]
    assert client.get(BASE + "/users").status_code == 404

    reader = client.post(BASE + "/admin/accounts", json={
        "handle": "reader", "password": PASSWORD,
    }).raise_for_status().json()
    assert reader["admin"] is False
    assert client.patch(BASE + f"/admin/accounts/{admin_id}", json={"active": False}).status_code == 422
    article = client.post(BASE + "/articles", json={
        "title": "Private field note", "text": "We must address the issue before noon.",
    }).raise_for_status().json()
    group = client.post(BASE + "/articles/groups", json={"name": "Notes"}).raise_for_status().json()
    sense = client.post(BASE + "/vocabulary", json={
        "term": "privateexample", "definition": "Personal definition",
    }).raise_for_status().json()
    exported = client.get(BASE + "/backups/personal").raise_for_status()
    assert exported.headers["cache-control"] == "no-store"
    assert exported.json()["articles"][0]["title"] == "Private field note"
    assert "Personal definition" in exported.text
    assert PASSWORD not in exported.text
    client.delete(BASE + "/auth/session").raise_for_status()
    assert not client.get(BASE + "/deployment").json()["authenticated"]

    auth = login("reader")
    assert not auth.json()["can_administer"]
    reader_cookie = client.cookies.get("yuelane_session")
    alternate_profile = {"X-Yuelane-User": str(admin_id)}
    assert client.get(BASE + "/users/me", headers=alternate_profile).json()["profile"]["id"] == reader["user_id"]
    assert client.get(BASE + "/admin/accounts", headers=alternate_profile).status_code == 403
    assert client.get(BASE + "/articles", headers=alternate_profile).json()["items"] == []
    exported = client.get(BASE + "/backups/personal", headers=alternate_profile).raise_for_status()
    assert exported.json()["profile"]["id"] == reader["user_id"]
    assert "Private field note" not in exported.text
    assert "Personal definition" not in exported.text
    assert client.get(BASE + f"/articles/{article['id']}", headers=alternate_profile).status_code == 404
    assert client.get(BASE + f"/articles/{article['uid']}/sense-marks").status_code == 404
    assert client.get(BASE + f"/articles/{article['uid']}/tide-map").status_code == 404
    assert client.get(BASE + f"/lexicon/senses/{sense['word_sense_id']}").status_code == 404
    assert client.get(BASE + "/vocabulary").json()["total"] == 0
    assert client.get(BASE + "/articles/groups").json() == []
    own_group = client.post(BASE + "/articles/groups", json={"name": "Notes"}).raise_for_status().json()
    assert own_group["id"] != group["id"]
    assert client.patch(BASE + "/users/me", json={"feeds": []}).status_code == 403
    assert client.post(BASE + "/articles/online/refresh").status_code == 404
    client.cookies.clear()

    login("editor")
    client.patch(BASE + f"/admin/accounts/{reader['user_id']}", json={"active": False}).raise_for_status()
    client.cookies.clear()
    client.cookies.set("yuelane_session", reader_cookie)
    assert client.get(BASE + "/vocabulary").status_code == 401
