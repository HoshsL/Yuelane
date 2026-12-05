"""Export the acting learner's records without credentials or other accounts."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    Annotation, AssistanceRecord, EchoSeen, FavoriteSentence, IndependenceAssessment,
    Lexeme, LocalReadingState, Paragraph, ParagraphEvent, PracticeSession, ReadingSession,
    ReviewCard, ReviewLog, SenseEventLog, User, UserSenseMastery, WordSense,
)
from app.models.article import Article, ArticleGroup


USER_RECORDS = (
    Annotation, AssistanceRecord, EchoSeen, FavoriteSentence, LocalReadingState,
    ParagraphEvent, PracticeSession, ReadingSession, ReviewCard, ReviewLog,
    SenseEventLog, UserSenseMastery,
)


def _row(item):
    return {column.name: getattr(item, column.key) for column in item.__table__.columns}


def personal_export(session: Session, user_id: int) -> dict:
    user = session.get(User, user_id)
    profile = _row(user)
    # API credentials are not needed to interpret learning data.
    profile["settings"] = {k: v for k, v in (user.settings or {}).items() if k != "ai"}
    records = {}
    senses = set()
    for model in USER_RECORDS:
        items = session.scalars(select(model).where(model.user_id == user_id)).all()
        records[model.__tablename__] = [_row(item) for item in items]
        senses.update(item.word_sense_id for item in items
                      if hasattr(item, "word_sense_id") and item.word_sense_id is not None)
    records["independence_assessment"] = [
        _row(item) for item in session.scalars(
            select(IndependenceAssessment).where(IndependenceAssessment.learner_key == str(user_id))
        )
    ]
    state_ids = [row["article_id"] for row in records["local_reading_state"]]
    articles = session.scalars(select(Article).where(or_(
        Article.owner_id == user_id,
        (Article.owner_id.is_(None) & Article.id.in_(state_ids)),
    ))).all()
    article_ids = [article.id for article in articles]
    word_senses = session.scalars(select(WordSense).where(WordSense.id.in_(senses))).all()
    lexeme_ids = {sense.lexeme_id for sense in word_senses}
    return {
        "format": "yuelane-personal-data", "version": 1, "profile": profile,
        "records": records,
        "articles": [_row(item) for item in articles],
        "paragraphs": [_row(item) for item in session.scalars(
            select(Paragraph).where(Paragraph.article_id.in_(article_ids)))],
        "article_groups": [_row(item) for item in session.scalars(
            select(ArticleGroup).where(ArticleGroup.owner_id == user_id))],
        "word_senses": [_row(item) for item in word_senses],
        "lexemes": [_row(item) for item in session.scalars(
            select(Lexeme).where(Lexeme.id.in_(lexeme_ids)))],
    }
