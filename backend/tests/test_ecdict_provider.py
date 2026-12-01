import sqlite3

from app.core.config import get_settings
from app.providers.dictionary import EcdictDictionary, get_dictionary_provider
from app.services import lexicon


def _database(path) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE stardict (
                word TEXT,
                phonetic TEXT,
                definition TEXT,
                translation TEXT,
                pos TEXT
            )
            """
        )
        connection.execute(
            "INSERT INTO stardict VALUES (?, ?, ?, ?, ?)",
            (
                "address",
                "əˈdres",
                "the details of where someone lives\nto deal with a problem or issue",
                "n. 地址\nv. 处理；应对",
                "n/v",
            ),
        )


def test_ecdict_provider_reads_senses_and_resolves_context(tmp_path, monkeypatch) -> None:
    path = tmp_path / "ecdict.db"
    _database(path)

    provider = EcdictDictionary(path)
    assert {record.pos for record in provider.lookup("address")} == {"n", "v"}
    assert all(record.source == "ecdict" for record in provider.lookup("address"))

    monkeypatch.setenv("YUELANE_ECDICT_PATH", str(path))
    get_settings.cache_clear()
    get_dictionary_provider.cache_clear()
    try:
        resolution = lexicon.resolve_surface(
            "We must address the problem carefully.",
            "address",
        )
        assert resolution.chosen is not None
        assert resolution.chosen.pos == "v"
        assert resolution.confidence >= 0.5
    finally:
        get_dictionary_provider.cache_clear()
        get_settings.cache_clear()


def test_entries_include_lemma_and_cues() -> None:
    entries = get_dictionary_provider().entries(limit=2)
    assert entries
    assert all(entry.lemma and entry.sense_key for entry in entries)
