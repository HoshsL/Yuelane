"""Export and restore one learner's private data as a portable JSON document.

Shared content (public articles, dictionary entries, analysis caches) is not
copied. References to it are stored by stable key — a sense key or an article
UUID — and resolved on restore, so a backup survives different primary keys.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, Uuid, delete, select
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.core.config import get_settings
from app.core.time import iso_utc, utcnow
from app.models.analysis import IndependenceAssessment
from app.models.annotations import Annotation, FavoriteSentence
from app.models.article import Article, ArticleGroup, LocalReadingState, Paragraph
from app.models.echo import EchoSentence, EchoSeen
from app.models.learning import AssistanceRecord, SenseEventLog, UserSenseMastery
from app.models.lexicon import Lexeme, WordSense, WordOccurrence
from app.models.practice import PracticeSession
from app.models.reading import ReadingSession
from app.models.review import ReviewCard, ReviewLog
from app.models.tidemap import ParagraphEvent
from app.models.user import User
from app.schemas.backup import BackupIn, BackupOut, BackupSummaryOut, profile_out

FORMAT = "yuelane-backup"
VERSION = 1

# insert order matters: cards precede logs, indexed sentences precede their use.
ROW_MODELS = {
    "mastery": UserSenseMastery,
    "assistance": AssistanceRecord,
    "sense_events": SenseEventLog,
    "reading_sessions": ReadingSession,
    "annotations": Annotation,
    "favorite_sentences": FavoriteSentence,
    "review_cards": ReviewCard,
    "review_logs": ReviewLog,
    "paragraph_events": ParagraphEvent,
    "practice_sessions": PracticeSession,
    "reading_state": LocalReadingState,
    "echo_sentences": EchoSentence,
    "echo_seen": EchoSeen,
}
INSERT_ORDER = (
    "mastery", "assistance", "sense_events", "reading_sessions", "annotations",
    "favorite_sentences", "review_cards", "review_logs", "paragraph_events",
    "echo_sentences", "practice_sessions", "reading_state", "echo_seen",
)


def export(session: Session, *, user_id: int) -> BackupOut:
    """Collect every row owned by the acting profile."""
    user = session.get(User, user_id)
    rows: dict[str, list[dict[str, Any]]] = {}
    sense_ids: set[int] = set()
    article_ids: set[int] = set()

    for name, model in ROW_MODELS.items():
        if model is EchoSentence:
            continue  # shared index; exported by reference from the user's own rows
        records = session.scalars(
            select(model)
            .where(model.user_id == user_id)
            .order_by(*model.__table__.primary_key.columns)
        )
        items = [_row_out(model, record) for record in records]
        rows[name] = items
        if hasattr(model, "word_sense_id"):
            sense_ids.update(item["word_sense_id"] for item in items if item.get("word_sense_id"))
        if hasattr(model, "article_ref"):
            article_ids.update(item["article_ref"] for item in items if item.get("article_ref"))
        if model is LocalReadingState:
            article_ids.update(item["article_id"] for item in items if item.get("article_id"))

    echo_ids = {
        item["sentence_ref"]
        for name in ("echo_seen", "practice_sessions")
        for item in rows[name]
        if item.get("sentence_ref")
    }
    rows["echo_sentences"] = [
        _row_out(EchoSentence, record)
        for record in session.scalars(
            select(EchoSentence).where(EchoSentence.id.in_(echo_ids)).order_by(EchoSentence.id)
        )
    ]

    assessments = session.scalars(
        select(IndependenceAssessment)
        .where(IndependenceAssessment.learner_key == str(user_id))
        .order_by(IndependenceAssessment.captured_at)
    )
    rows["assessments"] = [_row_out(IndependenceAssessment, record) for record in assessments]

    groups = session.scalars(
        select(ArticleGroup)
        .where(ArticleGroup.owner_id == _group_owner())
        .order_by(ArticleGroup.id)
    )
    rows["groups"] = [_row_out(ArticleGroup, record) for record in groups]

    owned = session.scalars(
        select(Article).where(Article.owner_id == user_id).order_by(Article.id)
    )
    articles = []
    for article in owned:
        item = _row_out(Article, article)
        item["paragraphs"] = [
            {"position": paragraph.position, "text": paragraph.text}
            for paragraph in article.paragraphs
        ]
        articles.append(item)
        article_ids.discard(article.id)

    article_refs = []
    for article_id in sorted(article_ids):
        article = session.get(Article, article_id)
        if article is not None:
            article_refs.append({"id": article.id, "uid": str(article.uid)})

    senses = []
    for sense in session.scalars(
        select(WordSense).where(WordSense.id.in_(sense_ids)).order_by(WordSense.id)
    ):
        item = _row_out(WordSense, sense)
        item.update({
            "lemma": sense.lexeme.lemma,
            "pos": sense.lexeme.pos,
            "phonetic": sense.lexeme.phonetic,
        })
        senses.append(item)

    return BackupOut(
        format=FORMAT,
        version=VERSION,
        exported_at=iso_utc(utcnow()),
        profile=profile_out(user),
        senses=senses,
        articles=articles,
        article_refs=article_refs,
        rows=rows,
    )


def restore(session: Session, *, payload: BackupIn, user_id: int) -> BackupSummaryOut:
    """Replace the acting profile with a backup, atomically.

    A replacement (rather than a merge) makes a restored snapshot identical to
    the exported one: deleted notes and cards stay deleted, and no duplicates
    appear after restoring twice.
    """
    unknown = set(payload.rows) - set(ROW_MODELS) - {"assessments", "groups"}
    if unknown:
        raise_api_error(
            422, "backup_unsupported_data", "备份含有无法识别的数据段",
            {"sections": sorted(unknown)},
        )

    user = session.get(User, user_id)
    _clear_profile(session, user_id=user_id)
    sense_map = _restore_senses(session, payload.senses)
    article_map = _restore_articles(session, payload.articles, user_id=user_id)
    for ref in payload.article_refs:
        uid = _uuid(ref.get("uid"))
        old_id = _int(ref.get("id"))
        if uid is None or old_id is None:
            continue
        article = session.scalar(select(Article).where(Article.uid == uid))
        if article is not None:
            article_map[old_id] = article.id

    group_map = _restore_groups(session, payload.rows.get("groups", []), user_id=user_id)
    for article_data in payload.articles:
        article = session.get(Article, article_map.get(_int(article_data.get("id"))))
        if article is None or "group_id" not in article_data:
            continue
        old_group = _int(article_data.get("group_id"))
        article.group_id = group_map.get(old_group) if old_group else None

    counts: dict[str, int] = {}
    card_map: dict[int, int] = {}
    echo_map: dict[int, int] = {}

    for name in INSERT_ORDER:
        model = ROW_MODELS[name]
        inserted = 0
        for raw in payload.rows.get(name, []):
            values = _row_in(model, raw)
            if values is None:
                continue
            if "user_id" in model.__table__.columns:
                values["user_id"] = user_id
            if model in (UserSenseMastery, AssistanceRecord, SenseEventLog, ParagraphEvent):
                values["word_sense_id"] = sense_map.get(values.get("word_sense_id"))
                if values["word_sense_id"] is None:
                    continue
            if model is ReviewCard:
                values["word_sense_id"] = sense_map.get(values.get("word_sense_id"))
                if values["word_sense_id"] is None:
                    continue
                values["article_ref"] = article_map.get(values.get("article_ref"))
            if model in (Annotation, FavoriteSentence, ReadingSession):
                values["article_ref"] = article_map.get(values.get("article_ref"))
                if values["article_ref"] is None:
                    continue
            if model is LocalReadingState:
                values["article_id"] = article_map.get(values.get("article_id"))
                if values["article_id"] is None:
                    continue
            if model is ReviewLog:
                values["card_id"] = card_map.get(values.get("card_id"))
                values["word_sense_id"] = sense_map.get(values.get("word_sense_id"))
                if values["card_id"] is None:
                    continue
            if model is EchoSeen:
                values["word_sense_id"] = sense_map.get(values.get("word_sense_id"))
                values["sentence_ref"] = echo_map.get(values.get("sentence_ref"))
                if values["word_sense_id"] is None or values["sentence_ref"] is None:
                    continue
            if model is PracticeSession:
                values["word_sense_id"] = sense_map.get(values.get("word_sense_id"))
                values["sentence_ref"] = echo_map.get(values.get("sentence_ref"))
            record = model(**values)
            session.add(record)
            session.flush()
            inserted += 1
            old_id = _int(raw.get("id"))
            if old_id is not None and model is ReviewCard:
                card_map[old_id] = record.id
            if old_id is not None and model is EchoSentence:
                echo_map[old_id] = record.id
        counts[name] = inserted

    counts["assessments"] = _restore_assessments(
        session, payload.rows.get("assessments", []), user_id=user_id
    )
    counts["groups"] = len(group_map)

    if not get_settings().auth_required:
        taken = session.scalar(
            select(User.id).where(User.name == payload.profile.name, User.id != user_id)
        )
        if taken is None:
            user.name = payload.profile.name
    user.settings = payload.profile.settings
    user.onboarded_at = _datetime(payload.profile.onboarded_at)
    session.commit()
    return BackupSummaryOut(restored=True, profile=user.name, counts=counts)


def _row_out(model: type, record: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for column in model.__table__.columns:
        value = getattr(record, column.name)
        if isinstance(value, datetime):
            result[column.name] = iso_utc(value)
        elif isinstance(value, UUID):
            result[column.name] = str(value)
        else:
            result[column.name] = value
    return result


def _row_in(model: type, raw: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    values: dict[str, Any] = {}
    for column in model.__table__.columns:
        if column.name == "id" or column.name not in raw:
            continue
        values[column.name] = _coerce(column, raw[column.name])
    return values


def _coerce(column: Any, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(column.type, Uuid):
        return value if isinstance(value, UUID) else _uuid(str(value))
    if isinstance(column.type, DateTime):
        return value if isinstance(value, datetime) else _datetime(str(value))
    return value


def _int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _uuid(value: Any) -> UUID | None:
    if isinstance(value, UUID):
        return value
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return None


def _datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _group_owner() -> int:
    from app.repositories.articles import group_owner
    return group_owner(0)


def _restore_senses(session: Session, items: list[dict[str, Any]]) -> dict[int, int]:
    result: dict[int, int] = {}
    for item in items:
        key = item.get("sense_key")
        old_id = _int(item.get("id"))
        if not isinstance(key, str) or old_id is None:
            continue
        sense = session.scalars(select(WordSense).where(WordSense.sense_key == key)).first()
        if sense is None:
            lemma = str(item.get("lemma") or key.split("#")[0])
            pos = item.get("pos")
            lexeme_query = select(Lexeme).where(Lexeme.lemma == lemma)
            lexeme_query = (
                lexeme_query.where(Lexeme.pos.is_(None)) if pos is None
                else lexeme_query.where(Lexeme.pos == pos)
            )
            lexeme = session.scalars(lexeme_query).first()
            if lexeme is None:
                lexeme = Lexeme(lemma=lemma, pos=pos, phonetic=item.get("phonetic"))
                session.add(lexeme)
                session.flush()
            sense = WordSense(
                lexeme_id=lexeme.id,
                sense_key=key,
                definition_zh=str(item.get("definition_zh") or ""),
                definition_en=item.get("definition_en"),
                source=str(item.get("source") or "user"),
                confidence=float(item.get("confidence") or 1.0),
            )
            session.add(sense)
            session.flush()
        result[old_id] = sense.id
    return result


def _restore_articles(session: Session, items: list[dict[str, Any]], *, user_id: int) -> dict[int, int]:
    result: dict[int, int] = {}
    for item in items:
        old_id = _int(item.get("id"))
        uid = _uuid(item.get("uid"))
        if old_id is None or uid is None:
            continue
        article = session.scalars(select(Article).where(Article.uid == uid)).first()
        if article is None:
            values = _row_in(Article, item)
            if values is None:
                continue
            values.update({
                "uid": uid,
                "owner_id": user_id if get_settings().auth_required else None,
                "edition_rank": None,
            })
            article = Article(**values)
            for paragraph in item.get("paragraphs", []):
                article.paragraphs.append(Paragraph(
                    position=int(paragraph["position"]), text=str(paragraph["text"])
                ))
            session.add(article)
            session.flush()
        result[old_id] = article.id
    return result


def _restore_groups(session: Session, items: list[dict[str, Any]], *, user_id: int) -> dict[int, int]:
    owner = user_id if get_settings().auth_required else _group_owner()
    result: dict[int, int] = {}
    for item in items:
        old_id = _int(item.get("id"))
        name = item.get("name")
        if old_id is None or not isinstance(name, str):
            continue
        group = session.scalars(
            select(ArticleGroup).where(ArticleGroup.owner_id == owner, ArticleGroup.name == name)
        ).first()
        if group is None:
            group = ArticleGroup(name=name, owner_id=owner)
            session.add(group)
            session.flush()
        result[old_id] = group.id
    return result


def _clear_profile(session: Session, *, user_id: int) -> None:
    """Remove the profile's own rows before writing the restored snapshot."""
    for model in (
        ReviewLog, ReviewCard, Annotation, FavoriteSentence, ReadingSession,
        ParagraphEvent, SenseEventLog, AssistanceRecord, UserSenseMastery,
        PracticeSession, LocalReadingState, EchoSeen,
    ):
        session.execute(delete(model).where(model.user_id == user_id))
    session.execute(
        delete(IndependenceAssessment).where(IndependenceAssessment.learner_key == str(user_id))
    )

    owned = session.scalars(select(Article.id).where(Article.owner_id == user_id)).all()
    if owned:
        session.execute(delete(Paragraph).where(Paragraph.article_id.in_(owned)))
        session.execute(delete(WordOccurrence).where(WordOccurrence.article_id.in_(
            select(Article.uid).where(Article.id.in_(owned))
        )))
        session.execute(delete(Article).where(Article.id.in_(owned)))
    if get_settings().auth_required:
        session.execute(delete(ArticleGroup).where(ArticleGroup.owner_id == user_id))


def _restore_assessments(session: Session, items: list[dict[str, Any]], *, user_id: int) -> int:
    count = 0
    for item in items:
        values = _row_in(IndependenceAssessment, item)
        if values is None:
            continue
        values["learner_key"] = str(user_id)
        values.setdefault("id", item.get("id"))
        session.add(IndependenceAssessment(**values))
        count += 1
    return count
