"""Wire every model into the metadata used by migrations."""

from app.models.echo import EchoLemma, EchoSeen, EchoSentence
from app.models.learning import AssistanceRecord, SenseEventLog, UserSenseMastery
from app.models.lexicon import Lexeme, WordOccurrence, WordSense
from app.models.tidemap import ParagraphEvent

__all__ = [
    "AssistanceRecord",
    "EchoLemma",
    "EchoSeen",
    "EchoSentence",
    "Lexeme",
    "ParagraphEvent",
    "SenseEventLog",
    "UserSenseMastery",
    "WordOccurrence",
    "WordSense",
]
