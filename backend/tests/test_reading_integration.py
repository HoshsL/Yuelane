from uuid import UUID

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db.base import Base
from app.models.lexicon import WordOccurrence
from app.services.lexicon import sense_marks
from app.services.reading_integration import (
    ReadingSentence,
    annotate_article_sentences,
    index_article_sentences,
)
from tests.ids import ARTICLE_1, SENTENCE_1


def test_reading_module_can_trigger_index_and_annotation_server_side() -> None:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    article_id = UUID(ARTICLE_1)
    sentence = ReadingSentence(
        sentence_id=UUID(SENTENCE_1),
        text="We must address the problem quickly.",
        difficulty_score=52.0,
    )

    try:
        with factory() as session:
            assert index_article_sentences(
                session,
                article_id=article_id,
                sentences=[sentence],
            ) == 1
            annotations, persisted = annotate_article_sentences(
                session,
                article_id=article_id,
                sentences=[sentence],
            )
            address = next(item for item in annotations if item.surface == "address")
            assert address.sense_key == "address#v#deal_with"
            assert persisted >= 1
            marks = sense_marks(session, article_id=article_id, user_id=1)
            assert any(sense.sense_key == "address#v#deal_with" for _o, _m, sense in marks)
    finally:
        engine.dispose()


def test_repeated_sentence_does_not_duplicate_occurrences() -> None:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    article_id = UUID(ARTICLE_1)
    sentence = ReadingSentence(
        sentence_id=UUID(SENTENCE_1),
        text="We must address the problem quickly.",
        difficulty_score=52.0,
    )

    def count_occurrences(session) -> int:
        return session.scalar(
            select(func.count()).select_from(WordOccurrence)
            .where(WordOccurrence.article_id == article_id)
        ) or 0

    try:
        with factory() as session:
            _annotations, persisted = annotate_article_sentences(
                session, article_id=article_id, sentences=[sentence, sentence]
            )
            stored = count_occurrences(session)
            assert persisted == stored > 0

            annotate_article_sentences(
                session, article_id=article_id, sentences=[sentence]
            )
            assert count_occurrences(session) == stored
    finally:
        engine.dispose()
