from app.core.config import DEFAULT_DATABASE_PATH, Settings


def test_database_defaults_to_repository_data_directory(monkeypatch) -> None:
    monkeypatch.delenv("YUELANE_DATABASE_URL", raising=False)
    settings = Settings(_env_file=None)

    assert settings.database_url == f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"


def test_database_url_can_be_overridden(monkeypatch) -> None:
    monkeypatch.setenv("YUELANE_DATABASE_URL", "sqlite:///custom.db")

    assert Settings(_env_file=None).database_url == "sqlite:///custom.db"
