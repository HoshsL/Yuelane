"""Walk the differentiation loop end to end against an in-memory database.

Run from the repository root with the backend environment active:

    python scripts/demo_differentiation.py

The script creates a temporary in-memory database, drives the four
differentiation features through the HTTP API in reading order, and prints the
responses that matter for a demonstration. It does not start a server and does
not touch ``data/yuelane.db``.
"""

import json
import sys
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registers the schema on Base.metadata)
from app.db.base import Base
from app.db.session import get_db
from app.main import app

ARTICLE_ID = "11111111-1111-4111-8111-111111111111"
SECOND_ARTICLE_ID = "22222222-2222-4222-8222-222222222222"
SENTENCE_10 = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10"
SENTENCE_11 = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa11"
SENTENCE_3 = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3"
PARAGRAPH_12 = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb12"
PARAGRAPH_13 = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb13"


def build_client() -> TestClient:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def show(step: str, payload: Any) -> None:
    print(f"\n--- {step} ---")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    client = build_client()
    with client:
        print("阅澜 Yuelane · 差异化功能演示")

        indexed = client.post(
            "/api/v1/echo/sentences",
            json={
                "items": [
                    {
                        "article_id": ARTICLE_ID,
                        "sentence_id": SENTENCE_10,
                        "text": "We must address the problem quickly.",
                        "difficulty_score": 52.0,
                    },
                    {
                        "article_id": SECOND_ARTICLE_ID,
                        "sentence_id": SENTENCE_3,
                        "text": "Leaders must address the crisis before winter.",
                        "difficulty_score": 58.0,
                    },
                ]
            },
        )
        show("1. 建立语境索引", indexed.json())
        indexed.raise_for_status()

        annotated = client.post(
            "/api/v1/lexicon/annotate",
            json={
                "article_id": ARTICLE_ID,
                "persist": True,
                "sentences": [
                    {"sentence_id": SENTENCE_10, "text": "We must address the problem quickly."},
                    {"sentence_id": SENTENCE_11, "text": "The address was noted."},
                ],
            },
        )
        show(
            "2. 词义标注（第二句位置缺线索，判为歧义且不入库）",
            {
                "annotations": [
                    {
                        "sentence_id": item["sentence_id"],
                        "surface": item["surface"],
                        "sense_key": item["sense_key"],
                        "confidence": item["confidence"],
                        "ambiguous": item["ambiguous"],
                    }
                    for item in annotated.json()["annotations"]
                ],
                "persisted": annotated.json()["persisted"],
            },
        )
        annotated.raise_for_status()

        marks = client.get(f"/api/v1/articles/{ARTICLE_ID}/sense-marks").json()
        sense_id = marks["marks"][0]["word_sense_id"]
        show(
            "3. 打开文章时的辅助等级",
            [
                {
                    "surface": mark["surface"],
                    "level": mark["level"],
                    "hint": mark["hint"],
                }
                for mark in marks["marks"]
            ],
        )

        for event in (
            {"paragraph_id": PARAGRAPH_12, "event_type": "paragraph_enter"},
            {"paragraph_id": PARAGRAPH_12, "event_type": "lookup", "word_sense_id": sense_id},
            {"paragraph_id": PARAGRAPH_12, "event_type": "explain_request"},
            {"paragraph_id": PARAGRAPH_12, "event_type": "repeat_read"},
            {"paragraph_id": PARAGRAPH_12, "event_type": "paragraph_exit", "dwell_seconds": 96.0},
            {"paragraph_id": PARAGRAPH_13, "event_type": "paragraph_exit", "dwell_seconds": 900.0},
        ):
            response = client.post(
                f"/api/v1/articles/{ARTICLE_ID}/paragraph-events",
                json=event,
            )
            response.raise_for_status()

        tide_map = client.get(f"/api/v1/articles/{ARTICLE_ID}/tide-map").json()
        show(
            "4. 阅读潮汐图（900 秒的段落按离开页面排除）",
            {
                "paragraphs": tide_map["paragraphs"],
                "excluded_dwells": tide_map["excluded_dwells"],
            },
        )

        for event_type, value in (("manual_override", 0.95),):
            after = client.post(
                "/api/v1/mastery/events",
                json={"word_sense_id": sense_id, "event_type": event_type, "value": value},
            ).json()
            show("5. 用户主动撤去辅助", after)

        updated = client.get(f"/api/v1/articles/{ARTICLE_ID}/sense-marks").json()
        show(
            "6. 同一篇文章，辅助等级已经改变",
            [
                {
                    "surface": mark["surface"],
                    "level": mark["level"],
                    "hint": mark["hint"],
                    "state": mark["state"],
                }
                for mark in updated["marks"]
            ],
        )

        candidates = client.get(
            "/api/v1/echo/candidates", params={"word_sense_id": sense_id}
        ).json()
        show(
            "7. 语境重逢：只返回仍是同一词义的新句子",
            [
                {
                    "sentence_id": item["sentence_id"],
                    "text": item["text"],
                    "confidence": item["confidence"],
                    "score": item["score"],
                }
                for item in candidates["candidates"]
            ],
        )

        if candidates["candidates"]:
            attempt = client.post(
                "/api/v1/echo/attempts",
                json={
                    "word_sense_id": sense_id,
                    "sentence_ref": candidates["candidates"][0]["sentence_ref"],
                    "correct": True,
                },
            ).json()
            show("8. 作答结果回写掌握度", attempt)

            remaining = client.get(
                "/api/v1/echo/candidates", params={"word_sense_id": sense_id}
            ).json()
            show("9. 同一句子不再重复出现", {"remaining": len(remaining["candidates"])})

    print("\n演示结束。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
