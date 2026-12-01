"""Environment-based application settings."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATABASE_PATH = REPOSITORY_ROOT / "data" / "yuelane.db"


class Settings(BaseSettings):
    """Settings shared by the local application and migration tooling."""

    model_config = SettingsConfigDict(
        env_prefix="YUELANE_",
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
    ecdict_path: str = str(REPOSITORY_ROOT / "data" / "ecdict.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()
