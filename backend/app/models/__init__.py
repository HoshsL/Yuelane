"""Wire every model into the metadata used by migrations."""

from app.models.learning import AssistanceRecord, SenseEventLog, UserSenseMastery
from app.models.lexicon import Lexeme, WordOccurrence, WordSense

__all__ = [
    "AssistanceRecord",
    "Lexeme",
    "SenseEventLog",
    "UserSenseMastery",
    "WordOccurrence",
    "WordSense",
]
