import sqlite3

import pytest

from app.local_backup import export_database, restore_database
from app.api.v1 import backups


def create_database(path, name="first", revision="v15"):
    with sqlite3.connect(path) as db:
        for table in ("users", "articles", "review_cards", "reading_sessions"):
            db.execute(f"CREATE TABLE {table} (name TEXT)")
        db.execute("CREATE TABLE alembic_version (version_num TEXT)")
        db.execute("INSERT INTO alembic_version VALUES (?)", (revision,))
        db.execute("INSERT INTO users VALUES (?)", (name,))


def profile(path):
    with sqlite3.connect(path) as db:
        return db.execute("SELECT name FROM users").fetchone()[0]


def test_snapshot_restore_and_safety_copy(tmp_path):
    live, snapshot, safety = (tmp_path / name for name in ("live.db", "snapshot.db", "before.db"))
    create_database(live)
    export_database(live, snapshot)
    with sqlite3.connect(live) as db:
        db.execute("UPDATE users SET name='second'")
    restore_database(snapshot, live, safety)
    assert profile(live) == "first"
    assert profile(safety) == "second"
    with pytest.raises(FileExistsError):
        export_database(live, snapshot)


def test_restore_rejects_wrong_version_before_modifying_database(tmp_path):
    live, snapshot, safety = (tmp_path / name for name in ("live.db", "snapshot.db", "before.db"))
    create_database(live, "current", "v15")
    create_database(snapshot, "old", "v14")
    with pytest.raises(ValueError, match="迁移版本不同"):
        restore_database(snapshot, live, safety)
    assert profile(live) == "current"
    assert not safety.exists()


def test_local_backup_download(client, tmp_path, monkeypatch):
    live = tmp_path / "live.db"
    create_database(live)
    monkeypatch.setattr(backups, "local_database", lambda: live)
    response = client.post("/api/v1/backups/local")
    assert response.status_code == 200
    assert response.content.startswith(b"SQLite format 3\x00")
    assert response.headers["cache-control"] == "no-store"
