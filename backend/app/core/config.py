"""Environment-based application settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas.article import Difficulty, Topic

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATABASE_PATH = REPOSITORY_ROOT / "data" / "yuelane-local.db"


class OnlineFeed(BaseModel):
    url: HttpUrl
    source: str = Field(min_length=1, max_length=120)
    topic: Topic = Topic.UNCATEGORIZED
    difficulty: Difficulty | None = None


# Publications whose feeds carry full article text in content:encoded or Atom
# content. Most newsrooms publish excerpts only, and this reader has no
# extraction pipeline, so a summary-only feed imports nothing. Every entry below
# was checked to yield complete articles; replace them in .env if you want other
# sources.
DEFAULT_FEEDS: tuple[OnlineFeed, ...] = (
    OnlineFeed(
        url="https://www.propublica.org/feeds/propublica/main",
        source="ProPublica",
        topic=Topic.SOCIETY,
        difficulty=Difficulty.ADVANCED,
    ),
    OnlineFeed(
        url="https://themarkup.org/feeds/rss.xml",
        source="The Markup",
        topic=Topic.TECHNOLOGY,
        difficulty=Difficulty.ADVANCED,
    ),
    OnlineFeed(
        url="https://news.mit.edu/rss/topic/research",
        source="MIT News",
        topic=Topic.SCIENCE,
        difficulty=Difficulty.INTERMEDIATE,
    ),
    OnlineFeed(
        url="https://kffhealthnews.org/feed/",
        source="KFF Health News",
        topic=Topic.SOCIETY,
        difficulty=Difficulty.INTERMEDIATE,
    ),
    OnlineFeed(
        url="https://www.openculture.com/feed",
        source="Open Culture",
        topic=Topic.CULTURE,
        difficulty=Difficulty.EASY,
    ),
)


class Settings(BaseSettings):
    """Settings shared by the local application and migration tooling."""

    model_config = SettingsConfigDict(
        env_prefix="YUELANE_",
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
    article_feeds: list[OnlineFeed] = Field(
        default_factory=lambda: list(DEFAULT_FEEDS), max_length=5
    )
    auto_create_schema: bool = True
    auth_required: bool = False
    session_cookie_secure: bool = True
    session_hours: int = Field(default=24, ge=1, le=168)
    ai_base_url: str = ""
    ai_api_key: str = ""
    ai_model: str = ""
    ai_timeout_seconds: float = 12.0
    ecdict_path: str = str(REPOSITORY_ROOT / "data" / "ecdict.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()
