"""API contracts for SyntaxLab, MirrorRead, Perspective and Independence Index."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SpanRole = Literal["main", "modifier", "connector"]


class SyntaxRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    sentence: str = Field(min_length=8, max_length=3000)
    local_only: bool = False
    require_ai: bool = False


class SyntaxSpan(BaseModel):
    start: int
    end: int
    role: SpanRole
    label: str
    explanation: str


class SyntaxClause(BaseModel):
    id: str
    text: str
    label: str
    start: int
    end: int
    depth: int
    parent_id: str | None = None


class DependencyNode(BaseModel):
    id: str
    label: str
    role: SpanRole
    detail: str
    children: list["DependencyNode"] = Field(default_factory=list)


class GrammarNote(BaseModel):
    role: SpanRole
    label: str
    explanation: str
    evidence: str


class SyntaxSentenceAnalysis(BaseModel):
    """Structural analysis for one sentence in the submitted text."""

    id: str
    sentence: str
    main_clause: str
    spans: list[SyntaxSpan]
    clauses: list[SyntaxClause]
    dependencies: list[DependencyNode]
    grammar_notes: list[GrammarNote]


class SyntaxAnalysis(BaseModel):
    id: str
    sentence: str
    main_clause: str
    translation: str | None = None
    ai_explanation: str | None = None
    spans: list[SyntaxSpan]
    clauses: list[SyntaxClause]
    dependencies: list[DependencyNode]
    grammar_notes: list[GrammarNote]
    sentences: list[SyntaxSentenceAnalysis] = Field(default_factory=list)
    provider: str
    analysis_mode: str
    generated: bool
    cached: bool = False
    confidence: float = Field(ge=0, le=1)


class MirrorRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=40, max_length=20000)
    target_level: Literal["A2", "B1", "B2"] = "B1"


class MirrorMapping(BaseModel):
    sentence_id: str
    source: str
    simplified: str
    numeric_facts: list[str] = Field(default_factory=list)
    explanation: str | None = None
    paragraph_index: int = 0


class FactCheck(BaseModel):
    numbers_preserved: bool
    sentences_covered: bool
    source_sentence_count: int
    mapped_sentence_count: int
    source_numbers: list[str]
    simplified_numbers: list[str]


class MirrorAnalysis(BaseModel):
    id: str
    title: str
    target_level: Literal["A2", "B1", "B2"]
    original: str
    simplified: str
    mappings: list[MirrorMapping]
    explanation: str | None = None
    explanation_status: str
    fact_check: FactCheck
    provider: str
    generated: bool
    cached: bool = False
    warning: str | None = None


class PerspectiveReport(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=64)
    source: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=40, max_length=20000)
    url: str | None = Field(default=None, max_length=2000)


class PerspectiveRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    event: str = Field(min_length=4, max_length=300)
    reports: list[PerspectiveReport] = Field(min_length=2, max_length=8)

    @field_validator("reports")
    @classmethod
    def unique_report_ids(cls, reports: list[PerspectiveReport]) -> list[PerspectiveReport]:
        ids = [report.id for report in reports]
        if len(ids) != len(set(ids)):
            raise ValueError("报告 ID 必须唯一")
        return reports


class Evidence(BaseModel):
    report_id: str
    report_title: str
    source: str
    quote: str
    url: str | None = None


class FactComparison(BaseModel):
    fact: str
    evidence: list[Evidence]


class DifferenceComparison(BaseModel):
    theme: str
    summary: str
    evidence: list[Evidence]


class ReportProfile(BaseModel):
    report_id: str
    title: str
    source: str
    stance: str
    framing_cues: list[str]
    summary: str


class PerspectiveAnalysis(BaseModel):
    id: str
    event: str
    common_facts: list[FactComparison]
    differences: list[DifferenceComparison]
    report_profiles: list[ReportProfile]
    method: str
    cached: bool = False
    warning: str


class IndependenceMetrics(BaseModel):
    unaided_accuracy: float = Field(ge=0, le=100)
    vocabulary_coverage: float = Field(ge=0, le=100)
    reading_speed_wpm: float = Field(ge=0, le=1000)
    transfer_accuracy: float = Field(ge=0, le=100)
    assistance_dependency: float = Field(ge=0, le=100)


class IndependenceRequest(BaseModel):
    metrics: IndependenceMetrics
    note: str = Field(default="", max_length=500)


class DimensionScore(BaseModel):
    key: str
    label: str
    raw_value: float
    score: float
    weight: float
    explanation: str


class IndependenceResult(BaseModel):
    id: str
    captured_at: datetime
    score: float
    band: str
    dimensions: list[DimensionScore]
    disclaimer: str


class IndependenceHistory(BaseModel):
    items: list[IndependenceResult]


class Capabilities(BaseModel):
    syntax: str
    mirror: str
    perspective: str
    independence: str
    ai_configured: bool
