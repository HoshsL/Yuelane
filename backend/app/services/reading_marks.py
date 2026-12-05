"""Resolve familiar spellings in context before placing hints in a paragraph."""

import re
from dataclasses import dataclass
from uuid import UUID, uuid5

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.algorithms import fsrs, lexidna, tidefade
from app.core.time import as_utc, utcnow
from app.algorithms.text import sentence_spans, split_sentences
from app.models.article import Article
from app.models.learning import UserSenseMastery
from app.models.lexicon import Lexeme, WordSense
from app.models.review import ReviewCard
from app.providers.dictionary import get_dictionary_provider
from app.services.articles import SENTENCE_NAMESPACE

WORD = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*")


@dataclass(frozen=True)
class ParagraphMark:
    """A marked word with an offset usable against the rendered paragraph."""

    word_sense_id: int | None
    sense_key: str | None
    lemma: str
    surface: str
    paragraph_index: int
    start: int
    end: int
    level: int
    hint: str | None
    kept: bool
    reason: str | None = None


@dataclass(frozen=True)
class VocabularyEntry:
    """One engaged sense, reduced to what rendering needs."""

    word_sense_id: int
    sense_key: str
    lemma: str
    definition: str
    custom: bool
    level: int
    kept: bool
    reason: str | None = None


def learner_vocabulary(session: Session, *, user_id: int) -> dict[str, dict[str, VocabularyEntry]]:
    """Group encountered senses by lemma without merging their mastery."""
    rows = session.execute(
        select(WordSense, Lexeme, UserSenseMastery)
        .join(Lexeme, Lexeme.id == WordSense.lexeme_id)
        .join(
            UserSenseMastery,
            and_(
                UserSenseMastery.word_sense_id == WordSense.id,
                UserSenseMastery.user_id == user_id,
            ),
        )
    ).all()
    if not rows:
        return {}

    cards = {card.word_sense_id: card for card in session.scalars(
        select(ReviewCard).where(ReviewCard.user_id == user_id)
    )}
    vocabulary: dict[str, dict[str, VocabularyEntry]] = {}
    for sense, lexeme, mastery in rows:
        card = cards.get(sense.id)
        level, reason = _current_assistance(mastery, card)
        entry = VocabularyEntry(
            word_sense_id=sense.id,
            sense_key=sense.sense_key,
            lemma=lexeme.lemma,
            definition=sense.definition_zh,
            custom=sense.source == "user",
            level=level,
            kept=card is not None,
            reason=reason,
        )
        vocabulary.setdefault(entry.lemma, {})[entry.sense_key] = entry
    return vocabulary


def _current_assistance(mastery: UserSenseMastery, card: ReviewCard | None) -> tuple[int, str | None]:
    """Offer one extra hint when the last reviewed memory has substantially faded.

    This is a display projection, not a write to mastery. A later learning event
    or manual override takes precedence over the older review estimate.
    """
    if not card or not card.last_review_at or card.stability <= 0 or mastery.level <= 0:
        return mastery.level, None
    reviewed = as_utc(card.last_review_at)
    if mastery.updated_at and as_utc(mastery.updated_at) > reviewed:
        return mastery.level, None
    elapsed = max(0.0, (utcnow() - reviewed).total_seconds() / 86400)
    recall = fsrs.retrievability(elapsed, card.stability)
    if recall >= 0.8:
        return mastery.level, None
    return mastery.level - 1, "距上次复习较久，按 FSRS 估计暂时多提供一级提示。"


def marks_for_article(
    session: Session, *, article: Article, user_id: int
) -> list[ParagraphMark]:
    """Mark every occurrence of the learner's vocabulary inside an article."""
    vocabulary = learner_vocabulary(session, user_id=user_id)
    if not vocabulary:
        return []

    dictionary = get_dictionary_provider()
    candidates = {lemma: dictionary.lookup(lemma) for lemma in vocabulary}
    marks: list[ParagraphMark] = []
    for paragraph in article.paragraphs:
        text = paragraph.text
        for start, end in sentence_spans(text):
            sentence = text[start:end]
            for match in WORD.finditer(text, start, end):
                surface = match.group()
                lemma = lexidna.lemmatise(surface)
                entries = vocabulary.get(lemma)
                if not entries:
                    continue
                senses = candidates[lemma]
                chosen = lexidna.resolve(sentence, surface, senses).chosen
                entry = entries.get(chosen.sense_key) if chosen else None
                if not chosen and len(entries) == 1:
                    only = next(iter(entries.values()))
                    if only.custom:
                        entry = only
                level = entry.level if entry else tidefade.LEVEL_FULL_GLOSS
                hint = entry.definition if entry else chosen.definition_zh if chosen else None
                marks.append(
                    ParagraphMark(
                        word_sense_id=entry.word_sense_id if entry else None,
                        sense_key=entry.sense_key if entry else chosen.sense_key if chosen else None,
                        lemma=lemma,
                        surface=surface,
                        paragraph_index=paragraph.position,
                        start=match.start(),
                        end=match.end(),
                        level=level,
                        hint=hint if level <= tidefade.LEVEL_HINT else None,
                        kept=entry.kept if entry else False,
                        reason=entry.reason if entry else None,
                    )
                )
    return marks


def level_counts(marks: list[ParagraphMark]) -> dict[int, int]:
    """Count marks per assistance level, including levels with no marks."""
    counts = {level: 0 for level in range(tidefade.MIN_LEVEL, tidefade.MAX_LEVEL + 1)}
    for mark in marks:
        counts[mark.level] = counts.get(mark.level, 0) + 1
    return counts


def sentence_offsets(article: Article) -> dict[UUID, tuple[int, int]]:
    """Map each derived sentence id to its paragraph position and start offset."""
    offsets: dict[UUID, tuple[int, int]] = {}
    for paragraph in article.paragraphs:
        text = paragraph.text
        cursor = 0
        for index, sentence in enumerate(split_sentences(text)):
            start = text.find(sentence, cursor)
            if start < 0:
                break
            offsets[uuid5(SENTENCE_NAMESPACE, f"{article.uid}:{paragraph.position}:{index}")] = (
                paragraph.position,
                start,
            )
            cursor = start + len(sentence)
    return offsets
