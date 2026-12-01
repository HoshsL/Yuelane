"""Splice sentence-level sense marks onto paragraph offsets.

The differentiation module stores where a sense appeared as a sentence id plus an
offset inside that sentence. The reader draws paragraphs, so something has to
translate between the two coordinate systems, and that translation belongs to the
reading module: it is the module that owns paragraphs and knows how it split them
into sentences.

Sentence ids are derived from ``(article uid, paragraph position, sentence
index)``, so the same split reproduces the same ids without storing a mapping.
"""

from dataclasses import dataclass
from uuid import UUID, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms import tidefade
from app.algorithms.text import split_sentences
from app.models.article import Article
from app.models.review import ReviewCard
from app.services import lexicon as lexicon_service
from app.services.articles import SENTENCE_NAMESPACE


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


def marks_for_article(
    session: Session, *, article: Article, user_id: int
) -> list[ParagraphMark]:
    """Return every stored mark of an article, positioned inside its paragraph."""
    rows = lexicon_service.sense_marks(session, article_id=article.uid, user_id=user_id)
    if not rows:
        return []

    offsets = sentence_offsets(article)
    paragraphs = {paragraph.position: paragraph.text for paragraph in article.paragraphs}
    kept = set(
        session.scalars(
            select(ReviewCard.word_sense_id).where(ReviewCard.user_id == user_id)
        )
    )

    marks: list[ParagraphMark] = []
    for occurrence, mastery, sense in rows:
        span = offsets.get(occurrence.sentence_id)
        if span is None:
            continue
        paragraph_index, sentence_start = span
        text = paragraphs.get(paragraph_index)
        if text is None:
            continue
        start = sentence_start + occurrence.start_offset
        end = sentence_start + occurrence.end_offset
        if end > len(text) or start >= end:
            continue
        level = mastery.level if mastery is not None else tidefade.LEVEL_FULL_GLOSS
        marks.append(
            ParagraphMark(
                word_sense_id=sense.id,
                sense_key=sense.sense_key,
                lemma=sense.lexeme.lemma,
                surface=occurrence.surface,
                paragraph_index=paragraph_index,
                start=start,
                end=end,
                level=level,
                hint=sense.definition_zh if level <= tidefade.LEVEL_HINT else None,
                kept=sense.id in kept,
            )
        )

    marks.sort(key=lambda mark: (mark.paragraph_index, mark.start))
    return marks


def level_counts(marks: list[ParagraphMark]) -> dict[int, int]:
    """Count marks per assistance level, including levels with no marks."""
    counts = {level: 0 for level in range(tidefade.MIN_LEVEL, tidefade.MAX_LEVEL + 1)}
    for mark in marks:
        counts[mark.level] = counts.get(mark.level, 0) + 1
    return counts
