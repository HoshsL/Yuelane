import asyncio
from collections.abc import Iterator

import httpx
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.analysis import AnalysisCache, IndependenceAssessment
from app.models.user import DEFAULT_USER_ID, User
from app.api.v1 import labs

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(test_engine)
session_factory_for_tests = sessionmaker(
    bind=test_engine,
    autoflush=False,
    expire_on_commit=False,
)
with session_factory_for_tests() as seed:
    seed.add(User(id=DEFAULT_USER_ID, name="本机用户"))
    seed.commit()

def _test_session() -> Iterator[Session]:
    with session_factory_for_tests() as session:
        yield session


def test_independence_api_persists_and_returns_history() -> None:
    with session_factory_for_tests() as session:
        session.execute(delete(AnalysisCache))
        session.execute(delete(IndependenceAssessment))
        session.commit()
    app.dependency_overrides[get_db] = _test_session

    async def run_requests() -> tuple[httpx.Response, httpx.Response]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            created = await client.post(
                "/api/v1/labs/independence/assess",
                json={
                    "metrics": {
                        "unaided_accuracy": 72,
                        "vocabulary_coverage": 80,
                        "reading_speed_wpm": 150,
                        "transfer_accuracy": 65,
                        "assistance_dependency": 40,
                    },
                    "note": "API test",
                },
            )
            history = await client.get(
                "/api/v1/labs/independence/history?limit=12"
            )
            return created, history

    try:
        created, history = asyncio.run(run_requests())
    finally:
        app.dependency_overrides.clear()

    assert created.status_code == 200
    assert created.json()["score"] > 0
    assert history.status_code == 200
    assert len(history.json()["items"]) == 1


def test_syntax_api_rejects_short_input() -> None:
    app.dependency_overrides[get_db] = _test_session

    async def request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.post(
                "/api/v1/labs/syntax/analyze",
                json={"sentence": "Short"},
            )

    try:
        response = asyncio.run(request())
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


def test_perspective_checks_ai_quotes_against_sources(client, monkeypatch):
    class Provider:
        configured = True

        def generate_json(self, _instructions, _payload):
            return {"common_facts": [{"fact": "两篇都报道了计划。", "evidence": [
                {"report_id": "a", "quote": "The city announced a plan."},
                {"report_id": "b", "quote": "The city announced a plan."},
            ]}], "differences": []}

    monkeypatch.setattr(labs, "get_ai_provider", lambda *_: Provider())
    body = {"event": "城市计划", "reports": [
        {"id": "a", "source": "A", "title": "A report", "text": "The city announced a plan. The report explains the timetable."},
        {"id": "b", "source": "B", "title": "B report", "text": "The city announced a plan. Another report describes its cost."},
    ]}
    response = client.post("/api/v1/labs/perspective/compare", json=body)
    assert response.status_code == 200
    assert response.json()["common_facts"][0]["evidence"][0]["source"] == "A"

    body["reports"][1]["text"] = "Another report describes the plan and its likely total cost."
    response = client.post("/api/v1/labs/perspective/compare", json=body)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "ai_invalid_analysis"


def test_mirror_requires_valid_ai_output(client, monkeypatch):
    class Provider:
        configured = True

        def generate_json(self, _instructions, _payload):
            return {"segments": [{"source": "The city built 10 schools last year.",
                                  "simplified": "The city built 9 schools last year."}]}

    monkeypatch.setattr(labs, "get_ai_provider", lambda *_: Provider())
    response = client.post("/api/v1/labs/mirror/read", json={
        "title": "Schools", "text": "The city built 10 schools last year. It opened them in September.",
        "target_level": "B1",
    })
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "ai_invalid_analysis"


def test_training_syntax_requires_ai(client, monkeypatch):
    class Provider:
        configured = True

        def generate_json(self, _instructions, _payload):
            return {"translation": "雨下得很大，我们待在家里。", "explanation": "前半句说明原因。"}

    monkeypatch.setattr(labs, "get_ai_provider", lambda *_: Provider())
    response = client.post("/api/v1/labs/syntax/analyze", json={
        "sentence": "Because it rained, we stayed at home.", "require_ai": True,
    })
    assert response.status_code == 200
    assert response.json()["ai_explanation"] == "前半句说明原因。"
    assert response.json()["generated"] is True
