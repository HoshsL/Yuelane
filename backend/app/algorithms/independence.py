"""Transparent composite score for the internal Independence Index."""

from __future__ import annotations

from uuid import uuid4

WEIGHTS = {
    "unaided_accuracy": 0.30,
    "vocabulary_coverage": 0.20,
    "reading_speed": 0.20,
    "transfer_accuracy": 0.20,
    "assistance": 0.10,
}
TARGET_READING_WPM = 180.0


def _band(score: float) -> str:
    if score >= 85:
        return "稳定独立"
    if score >= 70:
        return "稳步独立"
    if score >= 55:
        return "辅助减少中"
    return "基础积累中"


def assess_independence(metrics: dict) -> dict:
    speed_score = min(100.0, metrics["reading_speed_wpm"] / TARGET_READING_WPM * 100)
    assistance_score = 100.0 - metrics["assistance_dependency"]
    dimensions = [
        {
            "key": "unaided",
            "label": "无辅助理解",
            "raw_value": metrics["unaided_accuracy"],
            "score": metrics["unaided_accuracy"],
            "weight": WEIGHTS["unaided_accuracy"],
            "explanation": "无辅助理解题正确率，占 30%。",
        },
        {
            "key": "vocabulary",
            "label": "词汇覆盖",
            "raw_value": metrics["vocabulary_coverage"],
            "score": metrics["vocabulary_coverage"],
            "weight": WEIGHTS["vocabulary_coverage"],
            "explanation": "已掌握词义在当前材料中的覆盖率，占 20%。",
        },
        {
            "key": "speed",
            "label": "阅读速度",
            "raw_value": metrics["reading_speed_wpm"],
            "score": round(speed_score, 1),
            "weight": WEIGHTS["reading_speed"],
            "explanation": f"以 {int(TARGET_READING_WPM)} 词/分钟为内部参照，占 20%。",
        },
        {
            "key": "transfer",
            "label": "陌生语境迁移",
            "raw_value": metrics["transfer_accuracy"],
            "score": metrics["transfer_accuracy"],
            "weight": WEIGHTS["transfer_accuracy"],
            "explanation": "新语境中的理解与词义判断正确率，占 20%。",
        },
        {
            "key": "assistance",
            "label": "辅助独立性",
            "raw_value": metrics["assistance_dependency"],
            "score": round(assistance_score, 1),
            "weight": WEIGHTS["assistance"],
            "explanation": "100 减去辅助依赖程度，占 10%。",
        },
    ]
    score = round(sum(item["score"] * item["weight"] for item in dimensions), 1)
    return {
        "id": uuid4().hex,
        "score": score,
        "band": _band(score),
        "dimensions": dimensions,
        "disclaimer": (
            "该指数是阅澜内部学习反馈指标，用于观察个人趋势，"
            "不等同于标准化英语考试成绩。"
        ),
    }
