"""Dictionary provider boundary with seed and ECDICT implementations.

The differentiation module needs stable sense records rather than only word
definitions. The seed provider supplies hand-curated context cues for demos;
the ECDICT provider supplies broad vocabulary coverage from a local SQLite
copy. ECDICT is an adapter, not a second mastery store.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import REPOSITORY_ROOT, get_settings

_POS_PREFIX = re.compile(
    r"^(?P<pos>n|v|vt|vi|adj|adv|prep|pron|conj|num|art|int|aux)\.?\s+",
    re.IGNORECASE,
)
_DEFINITION_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")
_DEFINITION_STOPWORDS = {
    "about",
    "after",
    "also",
    "and",
    "another",
    "because",
    "being",
    "between",
    "from",
    "into",
    "more",
    "not",
    "that",
    "their",
    "them",
    "this",
    "through",
    "used",
    "with",
}


@dataclass(frozen=True)
class SenseRecord:
    """One dictionary sense with the cues that discriminate it."""

    sense_key: str
    lemma: str
    pos: str | None
    definition_zh: str
    definition_en: str | None = None
    cues: tuple[str, ...] = field(default_factory=tuple)
    phonetic: str | None = None
    source: str = "seed"


class DictionaryProvider(Protocol):
    """Look up senses and enumerate a bounded dictionary view."""

    def lookup(self, lemma: str) -> tuple[SenseRecord, ...]:
        """Return every known sense of ``lemma``; empty when unknown."""

    def find(self, sense_key: str) -> SenseRecord | None:
        """Return the sense identified by ``sense_key``."""

    def entries(self, *, limit: int = 200) -> tuple[SenseRecord, ...]:
        """Return a bounded list of entries for an API or debug view."""


class SeedDictionary:
    """A small in-process dictionary with hand-written sense cues."""

    def __init__(self, senses: tuple[SenseRecord, ...]) -> None:
        index: dict[str, list[SenseRecord]] = {}
        self._by_key: dict[str, SenseRecord] = {}
        for sense in senses:
            index.setdefault(sense.lemma, []).append(sense)
            self._by_key[sense.sense_key] = sense
        self._index = {lemma: tuple(items) for lemma, items in index.items()}

    def lookup(self, lemma: str) -> tuple[SenseRecord, ...]:
        return self._index.get(lemma.lower(), ())

    def find(self, sense_key: str) -> SenseRecord | None:
        return self._by_key.get(sense_key)

    def entries(self, *, limit: int = 200) -> tuple[SenseRecord, ...]:
        return tuple(self._by_key.values())[:limit]

    def lemmas(self) -> tuple[str, ...]:
        return tuple(sorted(self._index))


class EcdictDictionary:
    """Read senses from an ECDICT-compatible SQLite database.

    The expected table is ``stardict`` with the upstream ECDICT columns
    ``word``, ``phonetic``, ``definition``, ``translation`` and ``pos``.
    Connections are short-lived and read-only so the provider is safe in the
    local web server without holding a database lock on the source file.
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path).expanduser().resolve()
        if not self.path.is_file():
            raise FileNotFoundError(f"ECDICT database not found: {self.path}")
        self._validate()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        return connection

    def _validate(self) -> None:
        try:
            with self._connect() as connection:
                columns = {
                    row["name"]
                    for row in connection.execute("PRAGMA table_info(stardict)")
                }
        except sqlite3.DatabaseError as error:
            raise ValueError(f"Invalid ECDICT database: {self.path}") from error
        required = {"word", "definition", "translation", "pos"}
        if not required.issubset(columns):
            raise ValueError(
                "ECDICT stardict table must contain word, definition, translation and pos"
            )

    def lookup(self, lemma: str) -> tuple[SenseRecord, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT word, phonetic, definition, translation, pos
                FROM stardict
                WHERE word = ? COLLATE NOCASE
                ORDER BY word, pos
                LIMIT 40
                """,
                (lemma.lower(),),
            ).fetchall()
        return self._records(rows)

    def find(self, sense_key: str) -> SenseRecord | None:
        lemma = sense_key.split("#", 1)[0]
        return next(
            (record for record in self.lookup(lemma) if record.sense_key == sense_key),
            None,
        )

    def entries(self, *, limit: int = 200) -> tuple[SenseRecord, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT word, phonetic, definition, translation, pos
                FROM stardict
                WHERE translation <> '' OR definition <> ''
                ORDER BY word
                LIMIT ?
                """,
                (max(1, min(limit, 1000)),),
            ).fetchall()
        return self._records(rows)

    @staticmethod
    def _records(rows: list[sqlite3.Row]) -> tuple[SenseRecord, ...]:
        records: dict[str, SenseRecord] = {}
        for row in rows:
            lemma = str(row["word"]).strip().lower()
            if not lemma:
                continue
            translation_lines = _definition_lines(row["translation"])
            english_lines = _definition_lines(row["definition"])
            raw_pos = str(row["pos"] or "").strip()
            for index, chinese in enumerate(translation_lines):
                pos, chinese = _split_pos(chinese, raw_pos)
                english = english_lines[index] if index < len(english_lines) else None
                digest = hashlib.sha1(
                    f"{pos or ''}|{chinese}|{english or ''}".encode("utf-8")
                ).hexdigest()[:12]
                record = SenseRecord(
                    sense_key=f"{lemma}#{pos or 'x'}#ecdict-{digest}",
                    lemma=lemma,
                    pos=pos,
                    definition_zh=chinese,
                    definition_en=english,
                    cues=_definition_cues(english),
                    phonetic=str(row["phonetic"] or "").strip() or None,
                    source="ecdict",
                )
                records.setdefault(record.sense_key, record)
        return tuple(records.values())


def _definition_lines(value: object) -> list[str]:
    text = str(value or "").replace("\\n", "\n")
    lines = [
        segment.strip(" \t\r\n;；")
        for segment in re.split(r"[\r\n]+", text)
        if segment.strip(" \t\r\n;；")
    ]
    return lines[:32]


def _split_pos(value: str, raw_pos: str) -> tuple[str | None, str]:
    match = _POS_PREFIX.match(value)
    if match:
        return match.group("pos").lower(), value[match.end() :].strip()
    if raw_pos:
        raw_match = re.match(
            r"^(n|v|vt|vi|adj|adv|prep|pron|conj|num|art|int|aux)",
            raw_pos,
            re.IGNORECASE,
        )
        if raw_match:
            return raw_match.group(1).lower(), value
    return None, value


def _definition_cues(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    words = {
        word.lower()
        for word in _DEFINITION_WORD.findall(value)
        if len(word) > 3 and word.lower() not in _DEFINITION_STOPWORDS
    }
    return tuple(sorted(words)[:6])


SEED_SENSES: tuple[SenseRecord, ...] = (
    SenseRecord(
        "address#n#location",
        "address",
        "n",
        "地址；住址",
        "the details of where someone lives",
        ("lives", "home", "street", "postal", "mail"),
    ),
    SenseRecord(
        "address#v#deal_with",
        "address",
        "v",
        "处理；应对",
        "to deal with a problem or issue",
        ("problem", "issue", "concern", "challenge", "crisis", "question"),
    ),
    SenseRecord(
        "bank#n#finance",
        "bank",
        "n",
        "银行",
        "an institution that holds money",
        ("money", "account", "loan", "deposit", "interest", "payment"),
    ),
    SenseRecord(
        "bank#n#riverside",
        "bank",
        "n",
        "河岸",
        "the land alongside a river",
        ("river", "water", "shore", "current", "flood"),
    ),
    SenseRecord(
        "charge#v#bill",
        "charge",
        "v",
        "收费；要价",
        "to ask an amount of money for something",
        ("fee", "price", "cost", "amount", "pay", "dollar"),
    ),
    SenseRecord(
        "charge#n#accusation",
        "charge",
        "n",
        "指控",
        "a formal accusation of a crime",
        ("crime", "court", "accuse", "prosecutor", "trial"),
    ),
    SenseRecord(
        "charge#v#power",
        "charge",
        "v",
        "充电",
        "to put electricity into a battery",
        ("battery", "phone", "power", "electric", "plug"),
    ),
    SenseRecord(
        "light#n#illumination",
        "light",
        "n",
        "光；光线",
        "visible energy that lets things be seen",
        ("sun", "bright", "dark", "window", "lamp", "shadow"),
    ),
    SenseRecord(
        "light#adj#weight",
        "light",
        "adj",
        "轻的",
        "not heavy",
        ("weight", "heavy", "carry", "lift"),
    ),
    SenseRecord(
        "run#v#operate",
        "run",
        "v",
        "经营；管理",
        "to manage or operate something",
        ("company", "business", "store", "operation", "manage"),
    ),
    SenseRecord(
        "run#v#move_fast",
        "run",
        "v",
        "跑",
        "to move quickly on foot",
        ("fast", "race", "distance", "mile", "sprint"),
    ),
    SenseRecord(
        "issue#n#topic",
        "issue",
        "n",
        "问题；议题",
        "an important topic or problem for debate",
        ("problem", "debate", "concern", "policy", "public"),
    ),
    SenseRecord(
        "issue#v#publish",
        "issue",
        "v",
        "发布；发行",
        "to officially publish or supply something",
        ("statement", "report", "stamp", "notice", "release"),
    ),
    SenseRecord(
        "sense#n#meaning",
        "sense",
        "n",
        "意义；含义",
        "the meaning of a word or expression",
        ("meaning", "word", "phrase", "definition"),
    ),
    SenseRecord(
        "sense#n#feeling",
        "sense",
        "n",
        "感觉",
        "a feeling about something",
        ("feel", "smell", "taste", "touch", "intuition"),
    ),
    SenseRecord(
        "matter#v#importance",
        "matter",
        "v",
        "要紧；有关系",
        "to be important",
        ("important", "significant", "care", "whether"),
    ),
    SenseRecord(
        "matter#n#substance",
        "matter",
        "n",
        "物质",
        "physical substance",
        ("physical", "solid", "particle", "material"),
    ),
)

SEED_DICTIONARY = SeedDictionary(SEED_SENSES)


@lru_cache(maxsize=1)
def get_dictionary_provider() -> DictionaryProvider:
    """Use ECDICT when configured, otherwise retain the seed fallback."""
    configured = get_settings().ecdict_path.strip()
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            path = REPOSITORY_ROOT / path
        if path.is_file():
            return EcdictDictionary(path)
    return SEED_DICTIONARY
