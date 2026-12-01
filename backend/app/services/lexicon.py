"""LexiDNA service: resolve senses and persist occurrences."""

from collections.abc import Sequence

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.algorithms import lexidna
from app.models.learning import UserSenseMastery
from app.models.lexicon import Lexeme, WordOccurrence, WordSense
from app.providers.dictionary import SEED_DICTIONARY, DictionaryProvider, SenseRecord


class SenseNotFoundError(LookupError):
    """The requested word sense does not exist."""


def resolve_surface(
    sentence: str,
    surface: str,
    provider: DictionaryProvider | None = None,
) -> lexidna.Resolution:
    """Resolve which sense of ``surface`` the sentence uses."""
    active_provider = provider or SEED_DICTIONARY
    lemma = lexidna.lemmatise(surface)
    return lexidna.resolve(sentence, surface, active_provider.lookup(lemma))


def ensure_sense(session: Session, record: SenseRecord) -> WordSense:
    """Return the stored word sense for a dictionary entry, creating it once."""
    existing = session.scalars(
        select(WordSense).where(WordSense.sense_key == record.sense_key)
    ).first()
    if existing is not None:
        return existing

    lexeme = session.scalars(
        select(Lexeme).where(Lexeme.lemma == record.lemma, Lexeme.pos == record.pos)
    ).first()
    if lexeme is None:
        lexeme = Lexeme(lemma=record.lemma, pos=record.pos)
        session.add(lexeme)
        session.flush()

    sense = WordSense(
        lexeme_id=lexeme.id,
        sense_key=record.sense_key,
        definition_zh=record.definition_zh,
        definition_en=record.definition_en,
        source="seed",
        confidence=1.0,
    )
    session.add(sense)
    session.flush()
    return sense


def record_occurrence(
    session: Session,
    *,
    sense: WordSense,
    article_id: int,
    sentence_id: int,
    surface: str,
    start_offset: int,
    end_offset: int,
    confidence: float,
) -> WordOccurrence:
    """Store one occurrence, reusing an identical row when it already exists."""
    existing = session.scalars(
        select(WordOccurrence).where(
            WordOccurrence.sentence_id == sentence_id,
            WordOccurrence.start_offset == start_offset,
            WordOccurrence.word_sense_id == sense.id,
        )
    ).first()
    if existing is not None:
        return existing

    occurrence = WordOccurrence(
        article_id=article_id,
        sentence_id=sentence_id,
        word_sense_id=sense.id,
        surface=surface,
        start_offset=start_offset,
        end_offset=end_offset,
        confidence=confidence,
    )
    session.add(occurrence)
    session.commit()
    return occurrence


def sense_detail(session: Session, sense_id: int) -> WordSense:
    sense = session.get(WordSense, sense_id)
    if sense is None:
        raise SenseNotFoundError(sense_id)
    return sense


def sense_marks(
    session: Session,
    *,
    article_id: int,
    user_id: int,
) -> list[tuple[WordOccurrence, UserSenseMastery | None, WordSense]]:
    """Return every recorded occurrence of an article with the user's level."""
    statement = (
        select(WordOccurrence, UserSenseMastery, WordSense)
        .join(WordSense, WordSense.id == WordOccurrence.word_sense_id)
        .outerjoin(
            UserSenseMastery,
            and_(
                UserSenseMastery.word_sense_id == WordOccurrence.word_sense_id,
                UserSenseMastery.user_id == user_id,
            ),
        )
        .where(WordOccurrence.article_id == article_id)
        .order_by(WordOccurrence.sentence_id, WordOccurrence.start_offset)
    )
    return [tuple(row) for row in session.execute(statement).all()]


def level_counts(rows: Sequence[tuple]) -> dict[int, int]:
    """Count occurrences per assistance level; unstudied senses count as level 0."""
    counts = {0: 0, 1: 0, 2: 0, 3: 0}
    for _occurrence, mastery, _sense in rows:
        level = mastery.level if mastery is not None else 0
        counts[level] = counts.get(level, 0) + 1
    return counts
