"""Build the read-only SQLite dictionary used by the ECDICT provider."""

from __future__ import annotations

import argparse
import csv
import gzip
import sqlite3
from pathlib import Path
from typing import TextIO


COLUMNS = (
    "word",
    "phonetic",
    "definition",
    "translation",
    "pos",
    "collins",
    "oxford",
    "tag",
    "bnc",
    "frq",
    "exchange",
    "detail",
    "audio",
)


def open_text(path: Path) -> TextIO:
    if path.suffix.lower() == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open("r", encoding="utf-8-sig", newline="")


def build_database(source: Path, target: Path, *, batch_size: int = 5000) -> int:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.unlink(missing_ok=True)
    connection = sqlite3.connect(temporary)
    try:
        connection.execute(
            """
            CREATE TABLE stardict (
                word TEXT NOT NULL COLLATE NOCASE,
                phonetic TEXT,
                definition TEXT,
                translation TEXT,
                pos TEXT,
                collins INTEGER,
                oxford INTEGER,
                tag TEXT,
                bnc INTEGER,
                frq INTEGER,
                exchange TEXT,
                detail TEXT,
                audio TEXT,
                PRIMARY KEY (word, pos)
            )
            """
        )
        with open_text(source) as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames is None or "word" not in reader.fieldnames:
                raise ValueError("ECDICT CSV must contain a 'word' column")
            batch: list[tuple] = []
            count = 0
            for row in reader:
                word = (row.get("word") or "").strip()
                if not word:
                    continue
                batch.append(
                    tuple(
                        _integer_or_none(row.get(name))
                        if name in {"collins", "oxford", "bnc", "frq"}
                        else (row.get(name) or None)
                        for name in COLUMNS
                    )
                )
                if len(batch) >= batch_size:
                    _insert(connection, batch)
                    count += len(batch)
                    batch.clear()
            if batch:
                _insert(connection, batch)
                count += len(batch)
        connection.execute("CREATE INDEX ix_stardict_word ON stardict(word)")
        connection.commit()
    except Exception:
        connection.close()
        temporary.unlink(missing_ok=True)
        raise
    else:
        connection.close()
        temporary.replace(target)
    return count


def _insert(connection: sqlite3.Connection, batch: list[tuple]) -> None:
    placeholders = ", ".join("?" for _ in COLUMNS)
    connection.executemany(
        f"INSERT OR REPLACE INTO stardict ({', '.join(COLUMNS)}) VALUES ({placeholders})",
        batch,
    )


def _integer_or_none(value: str | None) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="stardict.csv or stardict.csv.gz")
    parser.add_argument(
        "--target",
        type=Path,
        default=Path("data/ecdict.db"),
        help="SQLite output path",
    )
    args = parser.parse_args()
    count = build_database(args.source, args.target)
    print(f"Imported {count} ECDICT rows into {args.target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
