from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db.base import Base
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
