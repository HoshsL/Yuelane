"""Wire every model into the metadata used by migrations."""

from app.models.account import Account, LoginSession
from app.models.annotations import Annotation, FavoriteSentence
from app.models.analysis import AnalysisCache, IndependenceAssessment
from app.models.article import Article, LocalReadingState, Paragraph
from app.models.echo import EchoLemma, EchoSeen, EchoSentence
from app.models.learning import AssistanceRecord, SenseEventLog, UserSenseMastery
from app.models.lexicon import Lexeme, WordOccurrence, WordSense
from app.models.practice import PracticeSession
from app.models.reading import ReadingSession
from app.models.review import ReviewCard, ReviewLog
from app.models.tidemap import ParagraphEvent
from app.models.user import User

__all__ = [
    "Account",
    "Annotation",
    "FavoriteSentence",
    "AnalysisCache",
    "Article",
    "AssistanceRecord",
    "EchoLemma",
    "EchoSeen",
    "EchoSentence",
    "IndependenceAssessment",
    "Lexeme",
    "LocalReadingState",
    "LoginSession",
    "Paragraph",
    "ParagraphEvent",
    "PracticeSession",
    "ReadingSession",
    "ReviewCard",
    "ReviewLog",
    "SenseEventLog",
    "User",
    "UserSenseMastery",
    "WordOccurrence",
    "WordSense",
]
