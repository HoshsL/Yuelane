"""ContextEcho: re-meet a word sense in a sentence the user has not read.

Retrieval has three steps:

1. index — sentences are stored with their lemmas, forming an inverted index;
2. filter — only sentences whose text still resolves to the requested sense
   are offered, so a "re-encounter" never tests a different meaning;
3. rank — by how strongly the sentence supports the sense and how close its
   difficulty is to the target.

Topic affinity is inferred from the profile's completed reading and stated goal.
"""

from collections.abc import Sequence
from collections import Counter
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.algorithms import lexidna
from app.core.config import get_settings
from app.core.time import utcnow
from app.models.article import Article, LocalReadingState
from app.models.echo import EchoLemma, EchoSeen, EchoSentence
from app.models.lexicon import Lexeme, WordSense
from app.models.user import User
from app.repositories.articles import article_scope
from app.providers.dictionary import get_dictionary_provider
from app.services.lexicon import SenseNotFoundError
from app.services.recommendations import _GOAL_TOPICS

MAX_CANDIDATES_SCANNED = 200
WEIGHT_EVIDENCE = 0.7
WEIGHT_DIFFICULTY = 0.3


@dataclass(frozen=True)
class IndexItem:
    """One sentence to add to the echo index."""

    article_id: UUID
    sentence_id: UUID
    text: str
    difficulty_score: float = 50.0


@dataclass(frozen=True)
class EchoCandidate:
    """A sentence offered as a new context for a word sense."""

    sentence_ref: int
    article_id: UUID
    sentence_id: UUID
    text: str
    difficulty_score: float
    confidence: float
    score: float
    reason: str


def index_sentences(session: Session, items: Sequence[IndexItem]) -> int:
    """Add or refresh sentences in the inverted index; returns indexed count."""
    indexed = 0
    for item in items:
        sentence = session.scalars(
            select(EchoSentence).where(
                EchoSentence.article_id == item.article_id,
                EchoSentence.sentence_id == item.sentence_id,
            )
        ).first()
        if sentence is None:
            sentence = EchoSentence(
                article_id=item.article_id,
                sentence_id=item.sentence_id,
                text=item.text,
                difficulty_score=item.difficulty_score,
            )
            session.add(sentence)
            session.flush()
        else:
            sentence.text = item.text
            sentence.difficulty_score = item.difficulty_score
            session.execute(delete(EchoLemma).where(EchoLemma.sentence_ref == sentence.id))

        existing = {
            row
            for row in session.scalars(
                select(EchoLemma.lemma).where(EchoLemma.sentence_ref == sentence.id)
            )
        }
        for lemma in _lemmas(item.text):
            if lemma not in existing:
                session.add(EchoLemma(sentence_ref=sentence.id, lemma=lemma))
        indexed += 1

    session.commit()
    return indexed


def candidates(
    session: Session,
    *,
    user_id: int,
    word_sense_id: int,
    limit: int = 5,
    target_difficulty: float = 50.0,
    exclude_articles: set[UUID] | None = None,
    exclude_sentences: set[int] | None = None,
    exclude_texts: set[str] | None = None,
) -> list[EchoCandidate]:
    """Return sentences that use ``word_sense_id`` in an unfamiliar context."""
    sense = session.get(WordSense, word_sense_id)
    if sense is None:
        raise SenseNotFoundError(word_sense_id)
    lemma = session.get(Lexeme, sense.lexeme_id).lemma

    seen = select(EchoSeen.sentence_ref).where(EchoSeen.user_id == user_id)
    query = (
        select(EchoSentence)
        .join(EchoLemma, EchoLemma.sentence_ref == EchoSentence.id)
        .where(EchoLemma.lemma == lemma, EchoSentence.id.not_in(seen))
    )
    if exclude_articles:
        query = query.where(EchoSentence.article_id.not_in(exclude_articles))
    if exclude_sentences:
        query = query.where(EchoSentence.id.not_in(exclude_sentences))
    if get_settings().auth_required:
        query = query.join(Article, Article.uid == EchoSentence.article_id).where(article_scope(user_id))
    else:
        query = query.where(EchoSentence.article_id.not_in(
            select(Article.uid).where(Article.owner_id.is_not(None)),
        ))
    pool = session.scalars(query.order_by(EchoSentence.id.desc()).limit(MAX_CANDIDATES_SCANNED)).all()

    topic_by_article = dict(session.execute(
        select(Article.uid, Article.topic).where(Article.uid.in_({item.article_id for item in pool}))
    ).all()) if pool else {}
    recent_topics = Counter(session.scalars(
        select(Article.topic).join(LocalReadingState, LocalReadingState.article_id == Article.id)
        .where(LocalReadingState.user_id == user_id, LocalReadingState.fraction >= 1)
        .order_by(LocalReadingState.last_read_at.desc().nulls_last()).limit(12)
    ).all())
    user = session.get(User, user_id)
    survey = (user.settings or {}).get("survey") or {} if user else {}
    goals = _GOAL_TOPICS.get(survey.get("goal"), set()) if isinstance(survey, dict) else set()

    excluded_contexts = {_context_key(text) for text in exclude_texts or ()}
    record = _dictionary_senses(sense.sense_key)
    results: list[EchoCandidate] = []
    for sentence in pool:
        if _context_key(sentence.text) in excluded_contexts:
            continue
        resolution = lexidna.resolve(sentence.text, lemma, record)
        if resolution.chosen is None or resolution.chosen.sense_key != sense.sense_key:
            continue
        if resolution.confidence < lexidna.MIN_CONFIDENCE:
            continue

        difficulty_part = 1.0 - min(abs(sentence.difficulty_score - target_difficulty) / 100.0, 1.0)
        score = WEIGHT_EVIDENCE * resolution.confidence + WEIGHT_DIFFICULTY * difficulty_part
        topic = topic_by_article.get(sentence.article_id)
        topic_match = topic is not None and topic != "uncategorized" and (topic in goals or recent_topics[topic] > 0)
        if topic_match:
            score = min(1.0, score + 0.05)
        results.append(
            EchoCandidate(
                sentence_ref=sentence.id,
                article_id=sentence.article_id,
                sentence_id=sentence.sentence_id,
                text=sentence.text,
                difficulty_score=sentence.difficulty_score,
                confidence=resolution.confidence,
                score=round(score, 3),
                reason=(
                    f"该句仍判定为同一词义（置信度 {resolution.confidence:.2f}），"
                    f"难度 {sentence.difficulty_score:.0f} 与目标 {target_difficulty:.0f} 的差距已计入排序"
                    + ("；主题符合阅读目标或近期阅读" if topic_match else "")
                ),
            )
        )

    results.sort(key=lambda item: (-item.score, item.sentence_ref))
    return results[:limit]


def candidates_for_senses(
    session: Session,
    *,
    user_id: int,
    word_sense_ids: Sequence[int],
    limit: int = 3,
    target_difficulty: float = 50.0,
) -> tuple[list[tuple[int, list[EchoCandidate]]], list[int]]:
    """Return candidates for several due senses at once.

    A review session usually has a batch of due senses; retrieving them
    together lets the caller decide which one to ask first using the coverage
    it gets back.
    """
    results: list[tuple[int, list[EchoCandidate]]] = []
    missing: list[int] = []
    for sense_id in word_sense_ids:
        try:
            results.append(
                (
                    sense_id,
                    candidates(
                        session,
                        user_id=user_id,
                        word_sense_id=sense_id,
                        limit=limit,
                        target_difficulty=target_difficulty,
                    ),
                )
            )
        except SenseNotFoundError:
            missing.append(sense_id)
    return results, missing


def mark_seen(
    session: Session,
    *,
    user_id: int,
    sentence_ref: int,
    word_sense_id: int,
    commit: bool = True,
) -> EchoSeen:
    """Record that a sentence was shown, so it is not offered again."""
    existing = session.scalars(
        select(EchoSeen).where(
            EchoSeen.user_id == user_id,
            EchoSeen.sentence_ref == sentence_ref,
        )
    ).first()
    if existing is not None:
        return existing

    seen = EchoSeen(
        user_id=user_id,
        sentence_ref=sentence_ref,
        word_sense_id=word_sense_id,
        seen_at=utcnow(),
    )
    session.add(seen)
    if commit:
        session.commit()
    return seen


def _lemmas(text: str) -> set[str]:
    return {lexidna.lemmatise(word) for word in lexidna.words(text)}


def _context_key(text: str) -> str:
    return " ".join(text.casefold().split())


def _dictionary_senses(sense_key: str):
    """Return every sense of the lemma so resolution can discriminate."""
    provider = get_dictionary_provider()
    record = provider.find(sense_key)
    return provider.lookup(record.lemma if record is not None else sense_key.split("#")[0])
