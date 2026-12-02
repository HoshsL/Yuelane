"""Dictionary provider boundary with seed and ECDICT implementations.

The differentiation module needs stable sense records rather than only word
definitions. The seed provider supplies hand-curated context cues for common homographs;
the ECDICT provider supplies broad vocabulary coverage from a local SQLite
copy. ECDICT is an adapter, not a second mastery store.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import re
import sqlite3
import threading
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
        self._local = threading.local()
        self._validate()

    def _connect(self) -> sqlite3.Connection:
        """Keep one read-only connection per thread.

        Annotating an article looks up hundreds of words; opening a fresh
        connection for each of them dominated the cost of loading an article.
        """
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True)
            connection.row_factory = sqlite3.Row
            self._local.connection = connection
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
            for record in records_from_fields(
                word=str(row["word"]),
                phonetic=row["phonetic"],
                definition=row["definition"],
                translation=row["translation"],
                pos=row["pos"],
                source="ecdict",
            ):
                records.setdefault(record.sense_key, record)
        return tuple(records.values())


def records_from_fields(
    *,
    word: object,
    phonetic: object,
    definition: object,
    translation: object,
    pos: object,
    source: str,
) -> tuple[SenseRecord, ...]:
    """Split one raw dictionary row into sense records.

    Shared by the SQLite reader and the bundle builder so a sense keeps the same
    key whichever provider supplied it: a word kept with the bundled dictionary
    still resolves after the full ECDICT file is installed.
    """
    lemma = str(word).strip().lower()
    if not lemma:
        return ()
    records: list[SenseRecord] = []
    seen: set[str] = set()
    translation_lines = _definition_lines(translation)
    english_lines = _definition_lines(definition)
    raw_pos = str(pos or "").strip()
    for index, chinese in enumerate(translation_lines):
        sense_pos, chinese = _split_pos(chinese, raw_pos)
        english = english_lines[index] if index < len(english_lines) else None
        digest = hashlib.sha1(
            f"{sense_pos or ''}|{chinese}|{english or ''}".encode("utf-8")
        ).hexdigest()[:12]
        sense_key = f"{lemma}#{sense_pos or 'x'}#ecdict-{digest}"
        if sense_key in seen:
            continue
        seen.add(sense_key)
        records.append(
            SenseRecord(
                sense_key=sense_key,
                lemma=lemma,
                pos=sense_pos,
                definition_zh=chinese,
                definition_en=english,
                cues=_definition_cues(english),
                phonetic=str(phonetic or "").strip() or None,
                source=source,
            )
        )
    return tuple(records)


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

BUNDLED_PATH = Path(__file__).resolve().parents[1] / "resources" / "dictionary.csv.gz"


class BundledDictionary:
    """The compact dictionary that ships with the repository.

    It is a frequency-ranked subset of ECDICT, so the application has working
    vocabulary without any download. Records carry their final sense keys, which
    keeps identity stable if the full ECDICT file is installed later.
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        index: dict[str, list[SenseRecord]] = {}
        self._by_key: dict[str, SenseRecord] = {}
        with gzip.open(self.path, "rt", encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                english = row.get("definition_en") or None
                record = SenseRecord(
                    sense_key=row["sense_key"],
                    lemma=row["lemma"],
                    pos=row.get("pos") or None,
                    definition_zh=row["definition_zh"],
                    definition_en=english,
                    cues=_definition_cues(english),
                    phonetic=row.get("phonetic") or None,
                    source="bundled",
                )
                index.setdefault(record.lemma, []).append(record)
                self._by_key[record.sense_key] = record
        self._index = {lemma: tuple(records) for lemma, records in index.items()}

    def lookup(self, lemma: str) -> tuple[SenseRecord, ...]:
        return self._index.get(lemma.lower(), ())

    def find(self, sense_key: str) -> SenseRecord | None:
        return self._by_key.get(sense_key)

    def entries(self, *, limit: int = 200) -> tuple[SenseRecord, ...]:
        return tuple(list(self._by_key.values())[:limit])


class CompositeDictionary:
    """Ask each provider in turn; the first one that knows the lemma answers."""

    def __init__(self, *providers: DictionaryProvider) -> None:
        self.providers = providers

    def lookup(self, lemma: str) -> tuple[SenseRecord, ...]:
        for provider in self.providers:
            found = provider.lookup(lemma)
            if found:
                return found
        return ()

    def find(self, sense_key: str) -> SenseRecord | None:
        for provider in self.providers:
            found = provider.find(sense_key)
            if found is not None:
                return found
        return None

    def entries(self, *, limit: int = 200) -> tuple[SenseRecord, ...]:
        collected: list[SenseRecord] = []
        for provider in self.providers:
            if len(collected) >= limit:
                break
            collected.extend(provider.entries(limit=limit - len(collected)))
        return tuple(collected[:limit])


@lru_cache(maxsize=1)
def _bundled_dictionary(path: Path) -> BundledDictionary:
    """Parse the shipped bundle once; rebuilding the index is pure overhead."""
    return BundledDictionary(path)


@lru_cache(maxsize=1)
def get_dictionary_provider() -> DictionaryProvider:
    """Prefer curated senses, then the widest dictionary available.

    The hand-written seed senses resolve ambiguous words far better than derived
    cues, so they answer first. Below them the full ECDICT file is used when it
    is configured, otherwise the subset bundled with the repository — a fresh
    checkout is never without a dictionary.
    """
    configured = get_settings().ecdict_path.strip()
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            path = REPOSITORY_ROOT / path
        if path.is_file():
            return CompositeDictionary(SEED_DICTIONARY, EcdictDictionary(path))
    if BUNDLED_PATH.is_file():
        return CompositeDictionary(SEED_DICTIONARY, _bundled_dictionary(BUNDLED_PATH))
    return CompositeDictionary(SEED_DICTIONARY)
