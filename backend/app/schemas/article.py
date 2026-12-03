"""REST contracts for article content and reading state."""

from enum import Enum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field


class Topic(str, Enum):
    SCIENCE = "science"
    ECONOMY = "economy"
    CULTURE = "culture"
    SOCIETY = "society"
    TECHNOLOGY = "technology"
    UNCATEGORIZED = "uncategorized"


class Origin(str, Enum):
    ONLINE = "online"
    IMPORTED = "imported"


class Difficulty(str, Enum):
    EASY = "easy"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class Duration(str, Enum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class ArticleImport(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
    source: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    author: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    topic: Topic = Topic.UNCATEGORIZED
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120_000)]


class ReadingPosition(BaseModel):
    paragraph_index: int = Field(ge=0, le=120_000)
    paragraph_offset: float = Field(ge=0, le=1)
    fraction: float = Field(ge=0, le=1)


class ReadingState(ReadingPosition):
    model_config = ConfigDict(from_attributes=True)

    bookmarked: bool


class BookmarkChange(BaseModel):
    bookmarked: bool


class ArticleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    source: str | None
    author: str | None
    topic: Topic
    intro: str | None
    cover_key: str | None
    cover_url: str | None = None
    reading_minutes: int
    reading: ReadingState
    origin: Origin = Origin.IMPORTED
    difficulty: Difficulty | None = None
    difficulty_score: int | None = None
    original_url: str | None = None
    group_id: int | None = None
    archived: bool = False
    has_history: bool = False

    @computed_field
    @property
    def cover(self) -> dict[str, str] | None:
        """Present the stored cover in the shape the reader already renders."""
        if not self.cover_url:
            return None
        return {"src": self.cover_url, "alt": self.title}


class ParagraphText(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    text: str


class ArticleDetail(ArticleSummary):
    uid: UUID
    paragraphs: list[ParagraphText]


class ArticlePage(BaseModel):
    items: list[ArticleSummary]
    has_more: bool


class EditorialEdition(BaseModel):
    featured: ArticleSummary | None
    picks: list[ArticleSummary]


class DiscoveryReading(BaseModel):
    recommended: ArticleSummary | None
    continuation: ArticleSummary | None
    recommendation_reason: str | None = None
    feeds_configured: bool


class FeedRefresh(BaseModel):
    added: int
    failed: int


class GroupCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)]


class GroupSummary(GroupCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class GroupChange(BaseModel):
    group_id: int | None = Field(ge=1, le=2_147_483_647)
