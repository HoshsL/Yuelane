"""Seed local demo profiles with deterministic study histories for UI scenarios.

Each profile is a normal local profile named ``演示 · ...`` so the app can switch
between them on the user page. Running the script never touches profiles outside
that prefix; pass ``--reset`` to replace the demo profiles it owns.

Run from the repository root:

    python scripts/seed_demo_data.py --scenario all --reset

Scenarios:

    cold     empty profile: empty report, empty vocabulary and review queue
    reader   reading only: no cards, dense calendar, continuation and bookmarks
    steady   40 words, balanced skills, a small due queue and practice records
    overdue  80 words, 45 due/overdue cards, low retention, forecast spike
    expert   120 words, 182-day history, high skills and rich practice records
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select

from app.db.session import get_session_factory
from app.models.article import Article, LocalReadingState
from app.models.learning import UserSenseMastery
from app.models.lexicon import Lexeme, WordSense
from app.models.practice import PracticeSession
from app.models.reading import ReadingSession
from app.models.review import ReviewCard, ReviewLog
from app.models.user import User
from app.services.insights import build_report
from app.services.users import delete_user

PREFIX = "演示 · "
NOW = datetime.now(timezone.utc)
LOCAL_OFFSET = int((datetime.now().astimezone().utcoffset() or timedelta()).total_seconds() // 60)
TODAY = (NOW + timedelta(minutes=LOCAL_OFFSET)).date()

STOPWORDS = {
    "about", "after", "again", "also", "among", "another", "because", "been", "before",
    "being", "between", "could", "does", "during", "each", "from", "have", "having",
    "into", "more", "most", "other", "over", "same", "some", "such", "than", "that",
    "their", "them", "then", "there", "these", "they", "this", "those", "through",
    "under", "until", "very", "were", "what", "when", "where", "which", "while",
    "with", "would", "your", "years", "first", "still", "just", "like", "made",
    "make", "took", "take", "came", "come", "gave", "given", "said", "says", "many",
    "much", "less", "least", "well", "even", "only", "often", "almost", "rather",
    "nearly", "itself", "however", "since", "enough", "outside", "total", "partly",
    "within", "without", "around", "across", "though", "although", "whether",
    "against", "between", "recent", "recently", "people", "percent", "million",
    "billion", "according", "including", "later", "earlier", "today", "world",
}

INFLECTION_MARKERS = ("过去式", "过去分词", "复数", "第三人称单数", "比较级", "最高级")


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    headline: str
    total: int
    mastered: int
    context: int
    logs: int
    retention: float
    active: int
    minutes: tuple[int, int]
    card_days: tuple[int, int]
    due: int
    overdue: tuple[int, int]
    history_days: int
    practices: int
    accuracy: float
    states: int
    articles: tuple[int, int]


SCENARIOS = {
    "cold": Scenario(
        "cold", "演示 · 冷启动", "空档案：空报告、空词库、空复习",
        total=0, mastered=0, context=0, logs=0, retention=0, active=0,
        minutes=(0, 0), card_days=(0, 0), due=0, overdue=(0, 0), history_days=30,
        practices=0, accuracy=0, states=0, articles=(74, 97),
    ),
    "reader": Scenario(
        "reader", "演示 · 纯阅读", "只读不复习：日历密集，词库为空",
        total=0, mastered=0, context=0, logs=0, retention=0, active=22,
        minutes=(18, 55), card_days=(0, 0), due=0, overdue=(0, 0), history_days=30,
        practices=0, accuracy=0, states=6, articles=(74, 97),
    ),
    "steady": Scenario(
        "steady", "演示 · 日常阅读", "40 词、18 个活跃日、少量待复习",
        total=40, mastered=24, context=32, logs=3, retention=0.86, active=18,
        minutes=(22, 50), card_days=(5, 28), due=8, overdue=(0, 0), history_days=30,
        practices=6, accuracy=0.82, states=5, articles=(78, 97),
    ),
    "overdue": Scenario(
        "overdue", "演示 · 复习积压", "80 词、45 张到期卡、保持率偏低",
        total=80, mastered=30, context=50, logs=2, retention=0.70, active=10,
        minutes=(15, 45), card_days=(10, 60), due=45, overdue=(1, 14), history_days=60,
        practices=4, accuracy=0.58, states=4, articles=(84, 97),
    ),
    "expert": Scenario(
        "expert", "演示 · 高熟练", "120 词、182 天历史、高能力与练习记录",
        total=120, mastered=100, context=108, logs=2, retention=0.92, active=28,
        minutes=(25, 75), card_days=(10, 150), due=6, overdue=(0, 2), history_days=182,
        practices=14, accuracy=0.93, states=8, articles=(74, 97),
    ),
}

STATE_FRACTIONS = {
    "reader": [0.35, 1.0, 0.68, 1.0, 1.0, 0.5],
    "steady": [0.42, 1.0, 1.0, 0.76, 1.0],
    "overdue": [0.6, 1.0, 1.0, 1.0],
    "expert": [0.15, 1.0, 1.0, 0.82, 1.0, 1.0, 0.6, 1.0],
}


def at(day_offset: int, hour: int = 10) -> datetime:
    return datetime.combine(TODAY - timedelta(days=day_offset), time(hour, 0), tzinfo=timezone.utc)


def active_offsets(count: int) -> list[int]:
    if count <= 0:
        return []
    if count == 1:
        return [0]
    return sorted({round(index * 29 / (count - 1)) for index in range(count)})


def load_senses(session) -> dict[str, list[tuple[WordSense, Lexeme]]]:
    by_lemma: dict[str, list[tuple[WordSense, Lexeme]]] = {}
    rows = session.execute(
        select(WordSense, Lexeme).join(Lexeme, Lexeme.id == WordSense.lexeme_id)
    ).all()
    for sense, lexeme in rows:
        definition = (sense.definition_zh or "").strip()
        if not (2 <= len(definition) <= 48):
            continue
        if definition.startswith("abbr.") or any(marker in definition for marker in ("男子名", "姓氏", "人名", "地名")):
            continue
        if any(marker in definition for marker in INFLECTION_MARKERS):
            continue
        by_lemma.setdefault(lexeme.lemma.lower(), []).append((sense, lexeme))
    for choices in by_lemma.values():
        choices.sort(key=lambda item: 0 if item[1].pos in {"n", "v", "vt", "vi", "adj", "adv"} else 1)
    return by_lemma


def article_rows(session, scenario: Scenario) -> list[Article]:
    return list(session.scalars(
        select(Article)
        .where(Article.id >= scenario.articles[0], Article.id <= scenario.articles[1])
        .order_by(Article.id.desc())
    ))


def build_word_pool(articles: list[Article], by_lemma, total: int, rng: random.Random):
    pool = []
    seen: set[str] = set()
    all_tokens = []
    for article in articles:
        for paragraph in article.paragraphs:
            all_tokens.extend(re.findall(r"[A-Za-z][A-Za-z'-]{3,}", paragraph.text))
    lowercase_forms = {token.lower() for token in all_tokens if token.islower()}
    for article in articles:
        for paragraph in article.paragraphs:
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph.text):
                for token in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", sentence):
                    lemma = token.lower()
                    if len(lemma) < 5 or lemma in STOPWORDS or lemma in seen or lemma not in by_lemma:
                        continue
                    if token[0].isupper() and lemma not in lowercase_forms:
                        continue
                    sense, lexeme = by_lemma[lemma][0]
                    seen.add(lemma)
                    pool.append((article, lemma, sense, sentence.strip()[:260]))
        if len(pool) >= total * 2:
            break
    if len(pool) < total:
        for lemma in sorted(by_lemma):
            if len(lemma) < 5 or lemma in seen or lemma in STOPWORDS:
                continue
            sense, lexeme = by_lemma[lemma][0]
            seen.add(lemma)
            article = articles[len(pool) % len(articles)]
            pool.append((article, lemma, sense, f'The article uses "{lemma}" while describing the same public question.'))
            if len(pool) >= total:
                break
    if len(pool) < total:
        raise SystemExit(f"only found {len(pool)} usable words for {total} cards")
    rng.shuffle(pool)
    return pool[:total]


def seed_cards(session, user: User, scenario: Scenario, pool, rng: random.Random) -> None:
    if not scenario.total:
        return
    active = active_offsets(scenario.active)
    total_logs = scenario.total * scenario.logs
    failures = round(total_logs * (1 - scenario.retention))
    ratings = [2] * failures + [4] * (total_logs - failures)
    ratings = ratings[:total_logs]
    for index, rating in enumerate(ratings):
        if rating == 4 and index % 4 == 0:
            ratings[index] = 3
    rng.shuffle(ratings)

    for index, (article, lemma, sense, sentence) in enumerate(pool):
        mastered = index < scenario.mastered
        learning = not mastered and index % 4 != 0
        stability = round(rng.uniform(30, 70), 1) if mastered else (round(rng.uniform(4, 12), 1) if learning else 0.0)
        created_offset = rng.randint(*scenario.card_days)
        created_at = at(created_offset, 9)
        due_at = (NOW - timedelta(days=rng.randint(*scenario.overdue), hours=rng.randint(0, 6))
                  if index < scenario.due else NOW + timedelta(days=2 + rng.randint(0, 25)))
        context = sentence if index < scenario.context else None
        card = ReviewCard(
            user_id=user.id,
            word_sense_id=sense.id,
            article_id=article.uid,
            article_ref=article.id,
            source_title=article.title,
            context=context,
            state="review" if mastered else ("learning" if learning else "new"),
            stability=stability,
            difficulty=round(rng.uniform(4.2, 7.4), 1),
            due_at=due_at,
            review_count=scenario.logs,
            lapse_count=0,
            scheduled_days=21.0 if mastered else 3.0,
            created_at=created_at,
            updated_at=created_at,
        )
        session.add(card)
        session.flush()

        eligible = [offset for offset in active if offset <= created_offset]
        if not eligible:
            eligible = active or [0]
        start = (index * scenario.logs) % len(eligible)
        offsets = sorted({eligible[(start + step) % len(eligible)] for step in range(scenario.logs)}, reverse=True)
        card_failures = 0
        for phase, offset in enumerate(offsets):
            rating = ratings.pop()
            if rating < 3:
                card_failures += 1
            reviewed_at = at(offset, 10 + phase)
            session.add(ReviewLog(
                card_id=card.id,
                user_id=user.id,
                word_sense_id=sense.id,
                rating=rating,
                state_before="new" if phase == 0 else ("learning" if phase == 1 else card.state),
                state_after="learning" if phase == 0 else card.state,
                elapsed_days=float(offset),
                scheduled_days=float([1, 3, 7, 21][min(phase, 3)]),
                stability_after=round(stability * (0.35 + phase * 0.3), 2),
                difficulty_after=round(card.difficulty + phase * 0.3, 2),
                retrievability=round(rng.uniform(0.78, 0.96), 3),
                reason="演示数据：模拟复习记录",
                reviewed_at=reviewed_at,
            ))
        if offsets:
            card.last_review_at = at(min(offsets), 10)
            card.lapse_count = card_failures
        level = 3 if mastered else (2 if learning and index % 2 == 0 else (1 if learning else 0))
        changed_at = at(min(offsets), 10) if offsets else created_at
        session.add(UserSenseMastery(
            user_id=user.id,
            word_sense_id=sense.id,
            mastery={3: 0.92, 2: 0.62, 1: 0.34, 0: 0.0}[level],
            level=level,
            consecutive_up=3 if level == 3 else (1 if level else 0),
            last_change_at=changed_at,
            first_seen_at=created_at,
            updated_at=changed_at,
        ))
        session.add(card)


def seed_reading(session, user: User, scenario: Scenario, articles: list[Article], rng: random.Random) -> None:
    for index, offset in enumerate(active_offsets(scenario.active)):
        article = articles[index % len(articles)]
        minutes = rng.randint(*scenario.minutes)
        session.add(ReadingSession(
            user_id=user.id,
            article_ref=article.id,
            article_id=article.uid,
            day=(TODAY - timedelta(days=offset)).isoformat(),
            seconds=minutes * 60,
            created_at=at(offset, 8),
            updated_at=at(offset, 9),
        ))
    for offset in range(30, scenario.history_days, 4):
        article = articles[(offset // 4) % len(articles)]
        minutes = rng.randint(10, 40)
        session.add(ReadingSession(
            user_id=user.id,
            article_ref=article.id,
            article_id=article.uid,
            day=(TODAY - timedelta(days=offset)).isoformat(),
            seconds=minutes * 60,
            created_at=at(offset, 8),
            updated_at=at(offset, 9),
        ))


def seed_states(session, user: User, scenario: Scenario, articles: list[Article]) -> None:
    fractions = STATE_FRACTIONS.get(scenario.key, [])
    for index in range(min(scenario.states, len(articles), len(fractions))):
        article = articles[index]
        session.add(LocalReadingState(
            user_id=user.id,
            article_id=article.id,
            paragraph_index=0,
            paragraph_offset=0,
            fraction=fractions[index],
            bookmarked=index % 3 == 0,
            last_read_at=at(1 + index, 9),
        ))


def seed_practice(session, user: User, scenario: Scenario, articles: list[Article], pool, rng: random.Random) -> None:
    kinds = ["reading", "transfer", "retention"]
    for index in range(scenario.practices):
        article = articles[index % len(articles)]
        kind = kinds[index % len(kinds)]
        accuracy = max(0.2, min(1.0, scenario.accuracy + rng.uniform(-0.08, 0.08)))
        correct = min(3, max(0, round(3 * accuracy)))
        if index % 6 == 0 and correct == 3:
            correct = 2
        submitted = at(rng.randint(0, min(29, max(1, scenario.history_days - 1))), 20)
        questions = [
            {
                "prompt": f"第 {number} 题：这段文字的主要目的是什么？",
                "context": article.title,
                "options": ["概括主旨", "说明原因", "比较观点"],
                "answer": 0,
                "evidence": "正文首段",
            }
            for number in range(1, 4)
        ]
        session.add(PracticeSession(
            id=uuid4(),
            user_id=user.id,
            kind=kind,
            source_key=f"demo-{scenario.key}-{index}",
            word_sense_id=None if kind == "reading" or not pool else pool[index % len(pool)][2].id,
            article_id=article.uid,
            interval_days=7 + index * 2 if kind == "retention" else None,
            questions=questions,
            reading=None,
            selections=[0, 0, 0],
            correct_count=correct,
            created_at=submitted - timedelta(minutes=10),
            submitted_at=submitted,
        ))


def remove_demo_profiles(session, keys: list[str]) -> None:
    for user in list(session.scalars(select(User).where(User.name.like(PREFIX + "%")))):
        if user.id == 1:
            continue
        if any(user.name == SCENARIOS[key].name for key in keys):
            delete_user(session, user_id=user.id)


def seed(session, key: str) -> None:
    scenario = SCENARIOS[key]
    rng = random.Random(key)
    if user := session.scalar(select(User).where(User.name == scenario.name)):
        print(f"{scenario.name} already exists (id={user.id}); pass --reset to replace it")
        return
    user = User(
        name=scenario.name,
        onboarded_at=NOW,
        settings={"survey": {"goal": "保持语感", "level": "能读一般新闻", "focus": "词汇记不牢", "demo": True}},
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    articles = article_rows(session, scenario)
    by_lemma = load_senses(session)
    pool = build_word_pool(articles, by_lemma, scenario.total, rng) if scenario.total else []

    seed_cards(session, user, scenario, pool, rng)
    seed_reading(session, user, scenario, articles, rng)
    seed_states(session, user, scenario, articles)
    seed_practice(session, user, scenario, articles, pool, rng)
    session.commit()

    report = build_report(session, user_id=user.id, offset_minutes=LOCAL_OFFSET, now=NOW)
    scores = " / ".join(str(skill.score) for skill in report.skills)
    print(f"created {scenario.name:<12} id={user.id:<3} cards={report.total_cards:<3} due={report.due_today:<3} skills={scores}  {scenario.headline}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", choices=[*SCENARIOS, "all"], default="all")
    parser.add_argument("--reset", action="store_true", help="replace demo profiles that already exist")
    args = parser.parse_args()

    keys = list(SCENARIOS) if args.scenario == "all" else [args.scenario]
    with get_session_factory()() as session:
        if args.reset:
            remove_demo_profiles(session, keys)
        elif any(session.scalar(select(User.id).where(User.name == SCENARIOS[key].name)) for key in keys):
            raise SystemExit("demo profiles already exist; pass --reset to replace them")
        for key in keys:
            seed(session, key)

    print("\nSwitch profiles on /user. Non-demo profiles are never modified.")


if __name__ == "__main__":
    main()
