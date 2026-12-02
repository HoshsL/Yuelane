"""Build the compact dictionary that ships with the repository.

The bundle is a frequency-ranked subset of ECDICT (MIT licensed, see
``backend/app/resources/ECDICT-LICENSE.txt``). It exists so a fresh checkout has
working vocabulary offline; installing the full ECDICT file supersedes it.

Sense keys are produced by the same code the runtime provider uses, so a word
kept against the bundle still resolves after the full dictionary is installed.

Usage:
    python scripts/build_bundled_dictionary.py ecdict.csv --words 20000
"""

from __future__ import annotations

import argparse
import csv
import gzip
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.providers.dictionary import records_from_fields  # noqa: E402

WORD = re.compile(r"^[A-Za-z][A-Za-z'-]*$")
FIELDS = ("sense_key", "lemma", "pos", "phonetic", "definition_zh", "definition_en")
NO_RANK = 10**9


def _rank(row: dict) -> int:
    """Lower is more frequent; ECDICT uses 0 for 'unknown'."""
    values = []
    for name in ("bnc", "frq"):
        try:
            value = int(row.get(name) or 0)
        except ValueError:
            value = 0
        if value > 0:
            values.append(value)
    return min(values) if values else NO_RANK


def build(source: Path, target: Path, *, words: int) -> tuple[int, int]:
    candidates: list[tuple[int, dict]] = []
    with source.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            word = (row.get("word") or "").strip()
            if not WORD.match(word) or not (row.get("translation") or "").strip():
                continue
            rank = _rank(row)
            if rank == NO_RANK:
                # Unranked entries are obscure terms a reader rarely meets, and
                # they would crowd out common words in a size-limited bundle.
                continue
            candidates.append((rank, row))

    candidates.sort(key=lambda item: (item[0], item[1]["word"].lower()))
    ranked = candidates[:words]

    target.parent.mkdir(parents=True, exist_ok=True)
    rows = 0
    with gzip.open(target, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for _frequency, row in ranked:
            for record in records_from_fields(
                word=row.get("word"),
                phonetic=row.get("phonetic"),
                definition=row.get("definition"),
                translation=row.get("translation"),
                pos=row.get("pos"),
                source="bundled",
            ):
                writer.writerow(
                    {
                        "sense_key": record.sense_key,
                        "lemma": record.lemma,
                        "pos": record.pos or "",
                        "phonetic": record.phonetic or "",
                        "definition_zh": record.definition_zh,
                        "definition_en": record.definition_en or "",
                    }
                )
                rows += 1
    return len(ranked), rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="ECDICT ecdict.csv")
    parser.add_argument(
        "--target",
        type=Path,
        default=Path("backend/app/resources/dictionary.csv.gz"),
    )
    parser.add_argument("--words", type=int, default=20_000)
    args = parser.parse_args()
    words, rows = build(args.source, args.target, words=args.words)
    size = args.target.stat().st_size / 1024
    print(f"Bundled {words} words / {rows} senses into {args.target} ({size:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
