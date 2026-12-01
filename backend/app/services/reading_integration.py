"""Server-side hooks called by the article/reading module."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lexicon import WordOccurrence
from app.services import echo as echo_service
from app.services import lexicon as lexicon_service


@dataclass(frozen=True)
class ReadingSentence:
    """Sentence data supplied by the reading module after article processing."""

    sentence_id: UUID
    text: str
    difficulty_score: float = 50.0


def index_article_sentences(
    session: Session,
    *,
    article_id: UUID,
    sentences: Sequence[ReadingSentence],
) -> int:
    """Refresh the ContextEcho index after an article is created or edited."""
    return echo_service.index_sentences(
        session,
        [
            echo_service.IndexItem(
                article_id=article_id,
                sentence_id=sentence.sentence_id,
                text=sentence.text,
                difficulty_score=sentence.difficulty_score,
            )
            for sentence in sentences
        ],
    )


def has_annotations(session: Session, *, article_id: UUID) -> bool:
    """Report whether sense marks were already stored for an article."""
    return (
        session.scalar(
            select(WordOccurrence.id).where(WordOccurrence.article_id == article_id).limit(1)
        )
        is not None
    )


def annotate_article_sentences(
    session: Session,
    *,
    article_id: UUID,
    sentences: Sequence[ReadingSentence],
    min_confidence: float = 0.5,
) -> tuple[list[lexicon_service.Annotation], int]:
    """Resolve and persist sense marks before the reader requests them."""
    annotations: list[lexicon_service.Annotation] = []
    for sentence in sentences:
        annotations.extend(
            lexicon_service.annotate_sentence(
                sentence.text,
                sentence_id=sentence.sentence_id,
            )
        )
    persisted = lexicon_service.persist_annotations(
        session,
        article_id=article_id,
        annotations=annotations,
        min_confidence=min_confidence,
    )
    return annotations, persisted
