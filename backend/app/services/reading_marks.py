"""Place the learner's vocabulary onto paragraph offsets.

The reader draws paragraphs; the differentiation module speaks in sentences and
sense ids. This module owns the mapping between the two, because it owns
paragraphs and knows how it split them into sentences.

Marks are found by scanning the text for words the learner has already engaged
with, not by replaying stored occurrences. A word can be ambiguous when the
article is annotated — no sense chosen, no occurrence stored — and still be kept
afterwards; scanning means such a word is underlined as soon as it enters the
notebook, wherever it appears.
"""

import re
from dataclasses import dataclass
from uuid import UUID, uuid5

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.algorithms import lexidna, tidefade
from app.algorithms.text import split_sentences
from app.models.article import Article
from app.models.learning import UserSenseMastery
from app.models.lexicon import Lexeme, WordSense
from app.models.review import ReviewCard
from app.services.articles import SENTENCE_NAMESPACE

WORD = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*")


@dataclass(frozen=True)
class ParagraphMark:
    """A marked word with an offset usable against the rendered paragraph."""

    word_sense_id: int
    sense_key: str
    lemma: str
    surface: str
    paragraph_index: int
    start: int
    end: int
    level: int
    hint: str | None
    kept: bool


@dataclass(frozen=True)
class VocabularyEntry:
    """One engaged sense, reduced to what rendering needs."""

    word_sense_id: int
    sense_key: str
    lemma: str
    definition: str
    level: int
    kept: bool


def learner_vocabulary(session: Session, *, user_id: int) -> dict[str, VocabularyEntry]:
    """Map each lemma the learner has touched to its least assisted sense."""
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

    kept = set(
        session.scalars(
            select(ReviewCard.word_sense_id).where(ReviewCard.user_id == user_id)
        )
    )
    vocabulary: dict[str, VocabularyEntry] = {}
    for sense, lexeme, mastery in rows:
        entry = VocabularyEntry(
            word_sense_id=sense.id,
            sense_key=sense.sense_key,
            lemma=lexeme.lemma,
            definition=sense.definition_zh,
            level=mastery.level,
            kept=sense.id in kept,
        )
        current = vocabulary.get(entry.lemma)
        # A lemma may have several engaged senses; the least assisted one
        # decides how the word looks in the text.
        if current is None or entry.level > current.level:
            vocabulary[entry.lemma] = entry
    return vocabulary


def marks_for_article(
    session: Session, *, article: Article, user_id: int
) -> list[ParagraphMark]:
    """Mark every occurrence of the learner's vocabulary inside an article."""
    vocabulary = learner_vocabulary(session, user_id=user_id)
    if not vocabulary:
        return []

    marks: list[ParagraphMark] = []
    for paragraph in article.paragraphs:
        for match in WORD.finditer(paragraph.text):
            surface = match.group()
            entry = vocabulary.get(lexidna.lemmatise(surface))
            if entry is None:
                continue
            marks.append(
                ParagraphMark(
                    word_sense_id=entry.word_sense_id,
                    sense_key=entry.sense_key,
                    lemma=entry.lemma,
                    surface=surface,
                    paragraph_index=paragraph.position,
                    start=match.start(),
                    end=match.end(),
                    level=entry.level,
                    hint=entry.definition if entry.level <= tidefade.LEVEL_HINT else None,
                    kept=entry.kept,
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
