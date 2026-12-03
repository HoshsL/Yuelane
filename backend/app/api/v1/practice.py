"""Server-graded factual reading and vocabulary exercises."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.api.dependencies import current_user_id
from app.core.time import as_utc
from app.db.session import get_db
from app.models.practice import PracticeSession
from app.schemas.practice import (
    PracticeExercise, PracticeFeedback, PracticeQuestion, PracticeResult,
    PracticeStart, PracticeSubmission, PracticeSubmit,
)
from app.services import practice

router = APIRouter(prefix="/practice", tags=["practice"])


@router.post("/sessions", response_model=PracticeExercise | None)
def start(
    payload: PracticeStart, db: Session = Depends(get_db), user_id: int = Depends(current_user_id),
) -> PracticeExercise | None:
    row = practice.start(db, user_id=user_id, kind=payload.kind)
    if row is None:
        return None
    return PracticeExercise(
        id=row.id, kind=row.kind, interval_days=row.interval_days, reading=row.reading,
        questions=[PracticeQuestion.model_validate(question) for question in row.questions],
    )


@router.post("/sessions/{session_id}/answers", response_model=PracticeSubmission)
def answer(
    session_id: UUID, payload: PracticeSubmit, db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> PracticeSubmission:
    row = practice.find(db, user_id=user_id, session_id=session_id)
    if row is None:
        raise_api_error(404, "practice_not_found", "未找到这次练习")
    try:
        graded = practice.submit(db, row=row, selections=payload.selections)
    except ValueError:
        raise_api_error(422, "practice_invalid_answers", "每道题需要选择一个有效答案")
    return PracticeSubmission(
        **_result(graded).model_dump(),
        feedback=[
            PracticeFeedback(selected=selection, answer=question["answer"], evidence=question["evidence"])
            for selection, question in zip(graded.selections, graded.questions)
        ],
    )


@router.get("/history", response_model=list[PracticeResult])
def history(db: Session = Depends(get_db), user_id: int = Depends(current_user_id)) -> list[PracticeResult]:
    return [_result(row) for row in practice.history(db, user_id=user_id)]


def _result(row: PracticeSession) -> PracticeResult:
    return PracticeResult(
        id=row.id, kind=row.kind, interval_days=row.interval_days,
        submitted_at=as_utc(row.submitted_at), correct=row.correct_count, total=len(row.questions),
    )
