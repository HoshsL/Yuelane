import asyncio
from collections.abc import Iterator

import httpx
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.core.identity import DEFAULT_USER_ID
from app.models.analysis import AnalysisCache, IndependenceAssessment
from app.models.user import User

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
