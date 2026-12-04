"""Profile backup endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import current_user_id
from app.db.session import get_db
from app.schemas.backup import BackupIn, BackupOut, BackupSummaryOut
from app.services import backup as service

router = APIRouter(prefix="/backup", tags=["backup"])


@router.get("/export", response_model=BackupOut)
def export_backup(
    session: Session = Depends(get_db), user_id: int = Depends(current_user_id),
) -> BackupOut:
    """Download every private row of the acting profile."""
    return service.export(session, user_id=user_id)


@router.post("/restore", response_model=BackupSummaryOut)
def restore_backup(
    payload: BackupIn, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> BackupSummaryOut:
    """Replace the acting profile with an exported snapshot."""
    return service.restore(session, payload=payload, user_id=user_id)
