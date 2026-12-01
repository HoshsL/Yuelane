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


class Settings(BaseSettings):
    """Settings shared by the local application and migration tooling."""

    model_config = SettingsConfigDict(
        env_prefix="YUELANE_",
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
    article_feeds: list[OnlineFeed] = Field(default_factory=list, max_length=5)
    auto_create_schema: bool = True
    ai_base_url: str = ""
    ai_api_key: str = ""
    ai_model: str = ""
    ai_timeout_seconds: float = 12.0
    ecdict_path: str = str(REPOSITORY_ROOT / "data" / "ecdict.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()
