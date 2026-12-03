"""Match available articles to each learner's next reading step."""

from collections import Counter
from dataclasses import dataclass
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.article import Article, LocalReadingState
from app.models.practice import PracticeSession
from app.models.review import ReviewLog
from app.models.user import User
from app.repositories import articles

_LEVEL_TARGET = (24, 39, 55, 73)
_GOAL_TOPICS = {
    "读懂专业资料": {"science", "technology"},
    "保持语感": {"culture", "society"},
    "准备考试": {"science", "society", "economy"},
}


@dataclass(frozen=True)
class Recommendation:
    article: Article
    reason: str


def next_reading(session: Session, *, user: User) -> Recommendation | None:
    candidates = list(session.scalars(articles.unread_articles(user_id=user.id).limit(100)))
    if not candidates:
        return None

    survey = (user.settings or {}).get("survey") or {}
    level = str(survey.get("level_index", ""))
    has_level = level in {"0", "1", "2", "3"}
    initial_target = _LEVEL_TARGET[int(level)] if has_level else _LEVEL_TARGET[1]
    history = session.execute(
        select(Article.topic, Article.difficulty_score)
        .join(LocalReadingState, LocalReadingState.article_id == Article.id)
        .where(LocalReadingState.user_id == user.id, LocalReadingState.fraction >= 1)
        .order_by(LocalReadingState.last_read_at.desc().nulls_last())
        .limit(12)
    ).all()
    known_scores = [score for _topic, score in history if score is not None]
    target = initial_target
    if known_scores:
        target = 0.65 * initial_target + 0.35 * mean(known_scores)

    ratings = list(session.scalars(
        select(ReviewLog.rating).where(ReviewLog.user_id == user.id)
        .order_by(ReviewLog.reviewed_at.desc(), ReviewLog.id.desc()).limit(20)
    ))
    if len(ratings) >= 4:
        retention = sum(rating >= 3 for rating in ratings) / len(ratings)
        target += (retention - 0.7) * 18
    checks = list(session.scalars(
        select(PracticeSession).where(
            PracticeSession.user_id == user.id, PracticeSession.kind == "reading",
            PracticeSession.submitted_at.is_not(None),
        ).order_by(PracticeSession.submitted_at.desc()).limit(6)
    ))
    tested = sum(len(check.questions) for check in checks)
    if tested >= 4:
        accuracy = sum(check.correct_count or 0 for check in checks) / tested
        target += (accuracy - 0.7) * 20
    target = max(10, min(90, target))

    topics = Counter(topic for topic, _score in history if topic != "uncategorized")
    goal_topics = _GOAL_TOPICS.get(survey.get("goal"), set())

    def rank(article: Article) -> tuple[float, int]:
        distance = abs(article.difficulty_score - target) if article.difficulty_score is not None else 55
        affinity = min(topics.get(article.topic, 0), 3) * 2 + (4 if article.topic in goal_topics else 0)
        return distance - affinity, -article.id

    match = min(candidates, key=rank)
    if match.difficulty_score is None:
        reason = "从你还没读过的文章中选出。"
    elif match.topic in goal_topics:
        reason = "主题符合你的阅读目标，难度也已计入匹配。"
    elif tested >= 4:
        reason = "结合最近的无辅助阅读结果匹配难度。"
    elif known_scores or len(ratings) >= 4:
        reason = "按最近的阅读与复习记录匹配难度。"
    elif has_level:
        reason = "按你填写的阅读水平匹配难度。"
    else:
        reason = "先从接近中等难度的文章开始。"
    return Recommendation(match, reason)
