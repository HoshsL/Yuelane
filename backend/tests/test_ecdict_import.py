import importlib.util
from pathlib import Path


def test_ecdict_csv_import_creates_queryable_sqlite(tmp_path) -> None:
    script = Path(__file__).resolve().parents[2] / "scripts" / "import_ecdict.py"
    spec = importlib.util.spec_from_file_location("import_ecdict", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    source = tmp_path / "stardict.csv"
    source.write_text(
        "word,phonetic,definition,translation,pos\n"
        'address,əˈdres,"to deal with a problem","v. 处理；应对",v\n',
        encoding="utf-8",
    )
    target = tmp_path / "ecdict.db"

    assert module.build_database(source, target) == 1
    assert target.is_file()

    import sqlite3

    with sqlite3.connect(target) as connection:
        assert connection.execute("SELECT word, translation FROM stardict").fetchone() == (
            "address",
            "v. 处理；应对",
        )
