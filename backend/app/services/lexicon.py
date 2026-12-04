"""LexiDNA service: resolve senses and persist occurrences."""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.algorithms import lexidna
from app.algorithms.text import STOPWORDS
from app.core.config import get_settings
from app.models.learning import UserSenseMastery
from app.models.lexicon import Lexeme, WordOccurrence, WordSense
from app.providers.dictionary import DictionaryProvider, SenseRecord, get_dictionary_provider

_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")


class SenseNotFoundError(LookupError):
    """The requested word sense does not exist."""


@dataclass(frozen=True)
class Annotation:
    """A surface form in a sentence that the dictionary can name."""

    sentence_id: UUID | None
    surface: str
    lemma: str
    start_offset: int
    end_offset: int
    sense_key: str | None
    confidence: float
    ambiguous: bool
    reason: str


def resolve_surface(
    sentence: str,
    surface: str,
    provider: DictionaryProvider | None = None,
) -> lexidna.Resolution:
    """Resolve which sense of ``surface`` the sentence uses."""
    active_provider = provider or get_dictionary_provider()
    lemma = lexidna.lemmatise(surface)
    return lexidna.resolve(sentence, surface, active_provider.lookup(lemma))


def annotate_sentence(
    text: str,
    *,
    sentence_id: UUID | None = None,
    provider: DictionaryProvider | None = None,
) -> list[Annotation]:
    """Resolve every dictionary-known word of a sentence.

    Words the dictionary does not cover are skipped: an unknown word is not
    evidence of anything, and returning it would flood the reader with
    unresolved marks.
    """
    active_provider = provider or get_dictionary_provider()
    annotations: list[Annotation] = []
    for match in _WORD.finditer(text):
        surface = match.group()
        lemma = lexidna.lemmatise(surface)
        if lemma in STOPWORDS:
            # Function words carry no sense worth learning; annotating them turns
            # every paragraph into a wall of marks.
            continue
        senses = active_provider.lookup(lemma)
        if not senses:
            continue
        resolution = lexidna.resolve(text, surface, senses)
        annotations.append(
            Annotation(
                sentence_id=sentence_id,
                surface=surface,
                lemma=lemma,
                start_offset=match.start(),
                end_offset=match.end(),
                sense_key=resolution.chosen.sense_key if resolution.chosen else None,
                confidence=resolution.confidence,
                ambiguous=resolution.ambiguous,
                reason=resolution.reason,
            )
        )
    return annotations


def persist_annotations(
    session: Session,
    *,
    article_id: UUID,
    annotations: Sequence[Annotation],
    min_confidence: float,
    provider: DictionaryProvider | None = None,
) -> int:
    """Store resolved annotations as occurrences; ambiguous ones are skipped."""
    active_provider = provider or get_dictionary_provider()
    stored = 0
    senses: dict[str, WordSense] = {}
    # Repeated sentences or the same word resolved twice would otherwise insert
    # the same location twice. Request sessions run with autoflush disabled, so
    # the pending first row is invisible to the duplicate check below.
    seen: set[tuple[str, UUID, int]] = set()
    for annotation in annotations:
        if annotation.sense_key is None or annotation.sentence_id is None:
            continue
        if annotation.confidence < min_confidence:
            continue
        location = (annotation.sense_key, annotation.sentence_id, annotation.start_offset)
        if location in seen:
            continue
        seen.add(location)
        sense = senses.get(annotation.sense_key)
        if sense is None:
            record = active_provider.find(annotation.sense_key)
            if record is None:
                continue
            sense = ensure_sense(session, record)
            senses[annotation.sense_key] = sense
        record_occurrence(
            session,
            sense=sense,
            article_id=article_id,
            sentence_id=annotation.sentence_id,
            surface=annotation.surface,
            start_offset=annotation.start_offset,
            end_offset=annotation.end_offset,
            confidence=annotation.confidence,
            commit=False,
        )
        stored += 1
    # One commit for the whole article: committing per occurrence turned a
    # 500-mark article into 500 fsyncs and several seconds of waiting.
    session.commit()
    return stored


def ensure_sense(session: Session, record: SenseRecord) -> WordSense:
    """Return the stored word sense for a dictionary entry, creating it once."""
    existing = session.scalars(
        select(WordSense).where(WordSense.sense_key == record.sense_key)
    ).first()
    if existing is not None:
        return existing

    lexeme = _ensure_lexeme(session, record.lemma, record.pos, record.phonetic)
    sense = WordSense(
        lexeme_id=lexeme.id,
        sense_key=record.sense_key,
        definition_zh=record.definition_zh,
        definition_en=record.definition_en,
        source=record.source,
        confidence=1.0,
    )
    session.add(sense)
    session.flush()
    return sense


def ensure_user_sense(
    session: Session,
    *,
    term: str,
    definition: str,
    pos: str | None = None,
) -> WordSense:
    """Store a sense the learner defined themselves.

    Local dictionaries never cover every word an article uses. Rather than
    refusing the word, the notebook keeps the learner's own definition under a
    ``user`` key, so the same spelling and meaning resolves to the same sense on
    the next article.
    """
    lemma = lexidna.lemmatise(term)
    digest = hashlib.sha1(f"{lemma}|{definition.strip()}".encode("utf-8")).hexdigest()[:12]
    sense_key = f"{lemma}#user#{digest}"

    existing = session.scalars(
        select(WordSense).where(WordSense.sense_key == sense_key)
    ).first()
    if existing is not None:
        return existing

    lexeme = _ensure_lexeme(session, lemma, pos, None)
    sense = WordSense(
        lexeme_id=lexeme.id,
        sense_key=sense_key,
        definition_zh=definition.strip(),
        definition_en=None,
        source="user",
        confidence=1.0,
    )
    session.add(sense)
    session.flush()
    return sense


def _ensure_lexeme(session: Session, lemma: str, pos: str | None, phonetic: str | None) -> Lexeme:
    statement = select(Lexeme).where(Lexeme.lemma == lemma)
    statement = (
        statement.where(Lexeme.pos.is_(None)) if pos is None else statement.where(Lexeme.pos == pos)
    )
    lexeme = session.scalars(statement).first()
    if lexeme is None:
        lexeme = Lexeme(lemma=lemma, pos=pos, phonetic=phonetic)
        session.add(lexeme)
        session.flush()
    elif phonetic and not lexeme.phonetic:
        lexeme.phonetic = phonetic
    return lexeme


def record_occurrence(
    session: Session,
    *,
    sense: WordSense,
    article_id: UUID,
    sentence_id: UUID,
    surface: str,
    start_offset: int,
    end_offset: int,
    confidence: float,
    commit: bool = True,
) -> WordOccurrence:
    """Store one occurrence, reusing an identical row when it already exists."""
    # Request sessions have autoflush disabled: without this, rows pending from
    # the same batch are invisible here and the unique constraint rejects them.
    session.flush()
    existing = session.scalars(
        select(WordOccurrence).where(
            WordOccurrence.article_id == article_id,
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
    if commit:
        session.commit()
    else:
        session.flush()
    return occurrence


def sense_detail(session: Session, sense_id: int, *, user_id: int | None = None) -> WordSense:
    sense = session.get(WordSense, sense_id) if 0 < sense_id < 2**31 else None
    if sense is None:
        raise SenseNotFoundError(sense_id)
    if get_settings().auth_required and sense.source == "user":
        known = session.scalar(select(UserSenseMastery.id).where(
            UserSenseMastery.user_id == user_id, UserSenseMastery.word_sense_id == sense_id,
        ))
        if known is None:
            raise SenseNotFoundError(sense_id)
    return sense


def sense_marks(
    session: Session,
    *,
    article_id: UUID,
    user_id: int,
) -> list[tuple[WordOccurrence, UserSenseMastery | None, WordSense]]:
    """Return every recorded occurrence of an article with the user's level.

    This is the raw view. What the reader draws comes from
    ``reading_marks.marks_for_article``, which scans the text for words the
    learner has actually engaged with rather than replaying every annotation.
    """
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
