"""Wire every model into the metadata used by migrations."""

from app.models.analysis import AnalysisCache, IndependenceAssessment
from app.models.article import Article, LocalReadingState, Paragraph
from app.models.echo import EchoLemma, EchoSeen, EchoSentence
from app.models.learning import AssistanceRecord, SenseEventLog, UserSenseMastery
from app.models.lexicon import Lexeme, WordOccurrence, WordSense
from app.models.tidemap import ParagraphEvent

__all__ = [
    "AnalysisCache",
    "Article",
    "AssistanceRecord",
    "EchoLemma",
    "EchoSeen",
    "EchoSentence",
    "IndependenceAssessment",
    "Lexeme",
    "LocalReadingState",
    "Paragraph",
    "ParagraphEvent",
    "SenseEventLog",
    "UserSenseMastery",
    "WordOccurrence",
    "WordSense",
]
