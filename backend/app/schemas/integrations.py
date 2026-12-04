"""Reserved front-end contracts for external integrations."""

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.schemas.article import Difficulty, Topic


class LinkRequest(BaseModel):
    url: HttpUrl
    topic: Topic = Topic.UNCATEGORIZED


class SourcePreview(BaseModel):
    url: HttpUrl
    source: str
    topic: Topic = Topic.UNCATEGORIZED
    difficulty: Difficulty | None = None


class ContextExplanationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    sentence: str = Field(min_length=1, max_length=3000)
    surface: str = Field(min_length=1, max_length=120)
    sense_key: str | None = Field(default=None, max_length=160)


class ContextExplanation(BaseModel):
    gloss: str
    explanation: str
    example: str | None = None
