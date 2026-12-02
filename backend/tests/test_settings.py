from app.core.config import DEFAULT_DATABASE_PATH, DEFAULT_FEEDS, Settings


def test_database_defaults_to_repository_data_directory(monkeypatch) -> None:
    monkeypatch.delenv("YUELANE_DATABASE_URL", raising=False)
    settings = Settings(_env_file=None)

    assert settings.database_url == f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"


def test_database_url_can_be_overridden(monkeypatch) -> None:
    monkeypatch.setenv("YUELANE_DATABASE_URL", "sqlite:///custom.db")

    assert Settings(_env_file=None).database_url == "sqlite:///custom.db"


def test_default_feeds_are_configured_and_within_the_limit(monkeypatch) -> None:
    monkeypatch.delenv("YUELANE_ARTICLE_FEEDS", raising=False)

    feeds = Settings(_env_file=None).article_feeds

    assert feeds == list(DEFAULT_FEEDS)
    assert 0 < len(feeds) <= 5
    assert len({feed.source for feed in feeds}) == len(feeds)


def test_feeds_can_be_replaced(monkeypatch) -> None:
    monkeypatch.setenv(
        "YUELANE_ARTICLE_FEEDS",
        '[{"url": "https://example.org/feed.xml", "source": "Example"}]',
    )

    feeds = Settings(_env_file=None).article_feeds

    assert [feed.source for feed in feeds] == ["Example"]


def test_feeds_can_be_cleared(monkeypatch) -> None:
    monkeypatch.setenv("YUELANE_ARTICLE_FEEDS", "[]")

    assert Settings(_env_file=None).article_feeds == []
