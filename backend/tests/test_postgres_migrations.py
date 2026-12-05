"""Optional real PostgreSQL migration checks in a disposable schema."""

import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services.users import create_user
from app.services.accounts import create_account
from app.db.session import get_db
from app.main import app


@pytest.mark.parametrize("legacy", [False, True])
def test_postgres_upgrade_in_isolated_schema(monkeypatch, legacy):
    source = os.getenv("YUELANE_TEST_POSTGRES_URL")
    if not source:
        pytest.skip("YUELANE_TEST_POSTGRES_URL is not configured")
    url = make_url(source)
    if url.get_backend_name() != "postgresql":
        raise ValueError("YUELANE_TEST_POSTGRES_URL must be PostgreSQL")
    schema = "test_yuelane_" + uuid4().hex
    admin = create_engine(url)
    isolated_url = url.update_query_dict({"options": f"-csearch_path={schema}"})
    isolated = create_engine(isolated_url)
    with admin.begin() as db:
        db.execute(text(f'CREATE SCHEMA "{schema}"'))
    try:
        monkeypatch.setenv("YUELANE_DATABASE_URL", isolated_url.render_as_string(hide_password=False))
        get_settings.cache_clear()
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        if legacy:
            command.upgrade(config, "v7")
            with isolated.begin() as db:
                db.execute(text("INSERT INTO articles (id, uid, title, topic, reading_minutes) "
                                "VALUES (1, '00000000-0000-0000-0000-000000000001', 'Legacy', 'science', 3)"))
                db.execute(text("INSERT INTO local_reading_state "
                                "(article_id, paragraph_index, paragraph_offset, fraction, bookmarked) "
                                "VALUES (1, 0, 0.25, 0.5, TRUE)"))
        command.upgrade(config, "head")
        command.check(config)
        with Session(isolated) as db:
            if legacy:
                row = db.execute(text("SELECT user_id, article_id, paragraph_offset, fraction, bookmarked "
                                      "FROM local_reading_state")).one()
                assert tuple(row) == (1, 1, 0.25, 0.5, True)
            profile = create_user(db, name="new profile")
            assert profile.id == (2 if legacy else 1)
        if not legacy:
            monkeypatch.setenv("YUELANE_AUTH_REQUIRED", "true")
            monkeypatch.setenv("YUELANE_SESSION_COOKIE_SECURE", "false")
            monkeypatch.setenv("YUELANE_AUTO_CREATE_SCHEMA", "false")
            get_settings.cache_clear()
            with Session(isolated) as db:
                create_account(db, handle="editor", password="test-password-2026", admin=True)

            def session_override():
                with Session(isolated) as db:
                    yield db

            app.dependency_overrides[get_db] = session_override
            try:
                with TestClient(app) as client:
                    assert client.post("/api/v1/auth/session", json={"handle": "editor", "password": "test-password-2026"}).status_code == 200
                    assert client.post("/api/v1/admin/accounts", json={"handle": "reader", "password": "test-password-2026"}).status_code == 201
                    article = client.post("/api/v1/articles", json={"title": "Private report", "text": "We must address the problem before noon."}).raise_for_status().json()
                    client.post("/api/v1/vocabulary", json={"term": "privateword", "definition": "私有词"}).raise_for_status()
                    assert "Private report" in client.get("/api/v1/backups/personal").raise_for_status().text
                    client.delete("/api/v1/auth/session").raise_for_status()
                    client.post("/api/v1/auth/session", json={"handle": "reader", "password": "test-password-2026"}).raise_for_status()
                    assert client.get(f"/api/v1/articles/{article['id']}").status_code == 404
                    assert client.get("/api/v1/vocabulary").json()["total"] == 0
                    exported = client.get("/api/v1/backups/personal").raise_for_status().text
                    assert "Private report" not in exported and "私有词" not in exported
            finally:
                app.dependency_overrides.clear()
    finally:
        isolated.dispose()
        with admin.begin() as db:
            db.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()
        get_settings.cache_clear()
