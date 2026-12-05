"""Consistent, whole-database SQLite backup and restore for local installations."""

from __future__ import annotations

import argparse
from contextlib import closing
import os
import sqlite3
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import get_settings

REQUIRED_TABLES = {"users", "articles", "review_cards", "reading_sessions"}


def local_database() -> Path:
    settings = get_settings()
    url = make_url(settings.database_url)
    if settings.auth_required or url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise ValueError("仅支持本地 SQLite 数据库。")
    return Path(url.database).resolve()


def inspect_database(connection: sqlite3.Connection) -> tuple[tuple[str, ...], tuple[tuple, ...]]:
    if connection.execute("PRAGMA quick_check").fetchone() != ("ok",):
        raise ValueError("数据库完整性检查失败。")
    names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not REQUIRED_TABLES <= names or "alembic_version" not in names:
        raise ValueError("文件不是已迁移的阅澜数据库。")
    revisions = tuple(sorted(row[0] for row in connection.execute("SELECT version_num FROM alembic_version")))
    if not revisions:
        raise ValueError("数据库缺少迁移版本。")
    schema = tuple(connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master "
        "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
    ))
    return revisions, schema


def open_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def export_database(source: Path, destination: Path) -> None:
    source, destination = source.resolve(), destination.resolve()
    if source == destination:
        raise ValueError("备份文件不能与当前数据库相同。")
    # Exclusive creation prevents accidentally replacing another backup.
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    try:
        with closing(open_readonly(source)) as origin, closing(sqlite3.connect(destination)) as copy:
            inspect_database(origin)
            origin.backup(copy)
            inspect_database(copy)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def restore_database(source: Path, destination: Path, safety_copy: Path) -> None:
    source, destination, safety_copy = source.resolve(), destination.resolve(), safety_copy.resolve()
    if len({source, destination, safety_copy}) != 3:
        raise ValueError("备份、目标和恢复前副本必须是不同文件。")
    # Validate before taking or changing any data. Only equal migration versions
    # can be restored; upgrade the application or the backup separately first.
    with closing(open_readonly(source)) as backup, closing(open_readonly(destination)) as current:
        if inspect_database(backup) != inspect_database(current):
            raise ValueError("备份与当前数据库的迁移版本不同。")
    export_database(destination, safety_copy)
    with closing(open_readonly(source)) as backup, closing(sqlite3.connect(destination)) as target:
        backup.backup(target)
        inspect_database(target)


def main() -> None:
    parser = argparse.ArgumentParser(description="本地版数据库备份和恢复；请先停止阅澜服务。")
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export")
    export.add_argument("file", type=Path)
    restore = sub.add_parser("restore")
    restore.add_argument("file", type=Path)
    restore.add_argument("--safety-copy", required=True, type=Path)
    restore.add_argument("--confirm", action="store_true", required=True)
    args = parser.parse_args()
    database = local_database()
    if args.command == "export":
        export_database(database, args.file)
        print("备份已创建。")
    else:
        restore_database(args.file, database, args.safety_copy)
        print("恢复完成；恢复前的数据已保存。")


if __name__ == "__main__":
    main()
