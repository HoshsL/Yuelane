"""Prepare local exercises and record their results once."""

from dataclasses import asdict
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.algorithms.practice import choice, comprehension_questions
from app.core.time import as_utc, utcnow
from app.models.article import Article, LocalReadingState
from app.models.lexicon import Lexeme, WordSense
from app.models.practice import PracticeSession
from app.models.review import ReviewCard
from app.providers.dictionary import get_dictionary_provider
from app.repositories.articles import unread_articles
from app.services import echo, mastery

RETENTION_WINDOWS = (1, 7, 30)


def start(session: Session, *, user_id: int, kind: str) -> PracticeSession | None:
    active = session.scalar(
        select(PracticeSession).where(
            PracticeSession.user_id == user_id, PracticeSession.kind == kind,
            PracticeSession.submitted_at.is_(None),
        ).order_by(PracticeSession.created_at.desc()).limit(1)
    )
    if active is not None:
        return active
    draft = (
        _reading_draft(session, user_id=user_id)
        if kind == "reading"
        else _vocabulary_draft(session, user_id=user_id, kind=kind, now=utcnow())
    )
    if draft is None:
        return None
    key = draft.source_key
    try:
        session.add(draft)
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.scalar(select(PracticeSession).where(
            PracticeSession.user_id == user_id, PracticeSession.source_key == key,
            PracticeSession.kind == kind, PracticeSession.submitted_at.is_(None),
        ))
        if existing is not None:
            return existing
        if session.scalar(select(PracticeSession.id).where(
            PracticeSession.user_id == user_id, PracticeSession.source_key == key,
        )) is not None:
            return None
        raise
    return draft


def _reading_draft(session: Session, *, user_id: int) -> PracticeSession | None:
    attempted = select(PracticeSession.article_id).where(
        PracticeSession.user_id == user_id, PracticeSession.kind == "reading",
        PracticeSession.article_id.is_not(None),
    )
    articles = session.scalars(
        unread_articles(user_id=user_id).where(Article.uid.not_in(attempted))
        .options(selectinload(Article.paragraphs)),
        execution_options={"yield_per": 32},
    )
    try:
        for article in articles:
            paragraphs = [paragraph.text for paragraph in article.paragraphs]
            if sum(map(len, paragraphs)) > 14_000:
                continue
            questions = comprehension_questions(paragraphs)
            if len(questions) >= 2:
                return PracticeSession(
                    user_id=user_id, kind="reading", source_key=f"article:{article.uid}",
                    article_id=article.uid, questions=[asdict(question) for question in questions],
                    reading={"title": article.title, "source": article.source, "paragraphs": paragraphs},
                )
    finally:
        articles.close()
    return None


def _retention_window(
    history: list[PracticeSession], *, now: datetime,
) -> int | None:
    initial = [as_utc(item.submitted_at) for item in history if item.kind == "transfer" and item.submitted_at]
    if not initial:
        return None
    completed = {item.interval_days for item in history}
    start_at = min(initial)
    return next((
        days for days in RETENTION_WINDOWS
        if days not in completed and now >= start_at + timedelta(days=days)
    ), None)


def _vocabulary_draft(
    session: Session, *, user_id: int, kind: str, now: datetime,
) -> PracticeSession | None:
    known_articles = set(session.scalars(
        select(Article.uid).join(LocalReadingState, LocalReadingState.article_id == Article.id)
        .where(LocalReadingState.user_id == user_id, LocalReadingState.fraction > 0)
    ))
    known_articles.update(session.scalars(select(PracticeSession.article_id).where(
        PracticeSession.user_id == user_id, PracticeSession.kind == "reading",
        PracticeSession.article_id.is_not(None),
    )))
    past = list(session.scalars(select(PracticeSession).where(
        PracticeSession.user_id == user_id, PracticeSession.word_sense_id.is_not(None),
    )))
    previous_sentences = {item.sentence_ref for item in past if item.sentence_ref is not None}
    previous_contexts = {question["context"] for item in past for question in item.questions}
    history: dict[int, list[PracticeSession]] = {}
    for item in past:
        if item.word_sense_id is not None:
            history.setdefault(item.word_sense_id, []).append(item)
    rows = list(session.execute(
        select(ReviewCard, WordSense, Lexeme.lemma)
        .join(WordSense, WordSense.id == ReviewCard.word_sense_id)
        .join(Lexeme, Lexeme.id == WordSense.lexeme_id)
        .where(ReviewCard.user_id == user_id)
        .order_by(ReviewCard.due_at, ReviewCard.id).limit(100)
    ))
    rows.sort(key=lambda row: len(history.get(row[0].word_sense_id, ())))
    dictionary = get_dictionary_provider()
    for card, sense, lemma in rows:
        interval = _retention_window(history.get(sense.id, []), now=now) if kind == "retention" else None
        if kind == "retention" and interval is None:
            continue
        alternatives = [
            entry.definition_zh for entry in dictionary.lookup(lemma)
            if entry.sense_key != sense.sense_key and entry.definition_zh != sense.definition_zh
        ]
        if not alternatives:
            continue
        excluded = known_articles | {item for item in (card.article_id,) if item is not None}
        candidates = echo.candidates(
            session, user_id=user_id, word_sense_id=sense.id, limit=8,
            exclude_articles=excluded, exclude_sentences=previous_sentences,
            exclude_texts=previous_contexts | ({card.context} if card.context else set()),
        )
        if not candidates:
            continue
        sources = dict(session.execute(
            select(Article.uid, Article.title).where(Article.uid.in_([item.article_id for item in candidates]))
        ).all())
        candidate = next((item for item in candidates if item.article_id in sources), None)
        if candidate is None:
            continue
        question = choice(
            f"句中的 {lemma} 用的是哪个意思？", candidate.text,
            sense.definition_zh, alternatives,
            f"{sources[candidate.article_id]}\n{candidate.text}",
        )
        return PracticeSession(
            user_id=user_id, kind=kind, source_key=f"sentence:{candidate.sentence_ref}",
            word_sense_id=sense.id, sentence_ref=candidate.sentence_ref, article_id=candidate.article_id,
            interval_days=interval, questions=[asdict(question)],
        )
    return None


def find(session: Session, *, user_id: int, session_id: UUID) -> PracticeSession | None:
    return session.scalar(select(PracticeSession).where(
        PracticeSession.id == session_id, PracticeSession.user_id == user_id,
    ))


def submit(session: Session, *, row: PracticeSession, selections: list[int]) -> PracticeSession:
    if row.submitted_at is not None:
        return row
    questions = row.questions
    if len(selections) != len(questions) or any(
        not 0 <= selected < len(question["options"])
        for selected, question in zip(selections, questions)
    ):
        raise ValueError("每道题需要选择一个有效答案")

    count = sum(selected == question["answer"] for selected, question in zip(selections, questions))
    result = session.execute(
        update(PracticeSession)
        .where(PracticeSession.id == row.id, PracticeSession.submitted_at.is_(None))
        .values(selections=selections, correct_count=count, submitted_at=utcnow())
    )
    if result.rowcount and row.word_sense_id is not None and row.sentence_ref is not None:
        echo.mark_seen(
            session, user_id=row.user_id, word_sense_id=row.word_sense_id,
            sentence_ref=row.sentence_ref, commit=False,
        )
        mastery.apply_event(
            session, user_id=row.user_id, word_sense_id=row.word_sense_id, article_id=row.article_id,
            event_type="transfer_correct" if count else "transfer_wrong", commit=False,
        )
    session.commit()
    session.refresh(row)
    return row


def history(session: Session, *, user_id: int) -> list[PracticeSession]:
    return list(session.scalars(
        select(PracticeSession).where(PracticeSession.user_id == user_id, PracticeSession.submitted_at.is_not(None))
        .order_by(PracticeSession.submitted_at.desc(), PracticeSession.id.desc()).limit(100)
    ))
