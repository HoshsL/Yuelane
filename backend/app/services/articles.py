"""Prepare imports without fetching external content."""

import re
from math import ceil
from uuid import UUID, uuid5

from app.algorithms.readability import difficulty_band, difficulty_score
from app.algorithms.text import split_sentences
from app.models.article import Article, Paragraph
from app.schemas.article import ArticleImport
from app.services.reading_integration import ReadingSentence

WORD = re.compile(r"[A-Za-z0-9]+(?:[’'-][A-Za-z0-9]+)*")
PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n+")

# Sentences are derived from stored paragraphs, so their ids must be derived
# too: the same paragraph text and position always yield the same id, which is
# what keeps annotation and indexing idempotent.
SENTENCE_NAMESPACE = UUID("2f6d3a0e-49f5-4f47-9c2a-71c0f4f0d1b8")


def prepare_article(data: ArticleImport) -> Article:
    text = data.text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = [part.strip() for part in PARAGRAPH_BREAK.split(text) if part.strip()]
    paragraphs = [
        Paragraph(position=index, text=re.sub(r"[ \t]*\n[ \t]*", " ", part))
        for index, part in enumerate(blocks)
    ]
    score = difficulty_score(paragraph.text for paragraph in paragraphs)
    return Article(
        title=data.title,
        source=data.source or None,
        author=data.author or None,
        topic=data.topic.value,
        reading_minutes=max(1, ceil(len(WORD.findall(text)) / 220)),
        difficulty=difficulty_band(score) if score is not None else None,
        difficulty_score=score,
        paragraphs=paragraphs,
    )


def reading_sentences(article: Article) -> list[ReadingSentence]:
    """Split stored paragraphs into the sentences the differentiation modules index."""
    sentences: list[ReadingSentence] = []
    for paragraph in article.paragraphs:
        for index, text in enumerate(split_sentences(paragraph.text)):
            sentences.append(
                ReadingSentence(
                    sentence_id=uuid5(
                        SENTENCE_NAMESPACE, f"{article.uid}:{paragraph.position}:{index}"
                    ),
                    text=text,
                    difficulty_score=article.difficulty_score if article.difficulty_score is not None else 50,
                )
            )
    return sentences
