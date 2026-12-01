"""Cache and persistence helpers for local analyses."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analysis import AnalysisCache, IndependenceAssessment


def content_hash(payload: dict) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def find_analysis(db: Session, feature: str, digest: str) -> dict | None:
    statement = select(AnalysisCache).where(
        AnalysisCache.feature == feature,
        AnalysisCache.content_hash == digest,
    )
    record = db.scalar(statement)
    return record.result_json if record else None


def save_analysis(
    db: Session, feature: str, digest: str, provider: str, result: dict
) -> None:
    db.add(
        AnalysisCache(
            feature=feature,
            content_hash=digest,
            provider=provider,
            result_json=result,
        )
    )
    db.commit()


def store_independence(
    db: Session,
    learner_key: str,
    metrics: dict,
    result: dict,
    note: str,
) -> IndependenceAssessment:
    record = IndependenceAssessment(
        id=result["id"],
        learner_key=learner_key,
        captured_at=datetime.now(UTC),
        unaided_accuracy=metrics["unaided_accuracy"],
        vocabulary_coverage=metrics["vocabulary_coverage"],
        reading_speed_wpm=metrics["reading_speed_wpm"],
        transfer_accuracy=metrics["transfer_accuracy"],
        assistance_dependency=metrics["assistance_dependency"],
        score=result["score"],
        band=result["band"],
        dimensions_json=result["dimensions"],
        note=note,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def independence_result(record: IndependenceAssessment) -> dict:
    return {
        "id": record.id,
        "captured_at": record.captured_at,
        "score": record.score,
        "band": record.band,
        "dimensions": record.dimensions_json,
        "disclaimer": (
            "该指数是阅澜内部学习反馈指标，用于观察个人趋势，"
            "不等同于标准化英语考试成绩。"
        ),
    }
