"""Whole-database backup download for local SQLite installations."""

from tempfile import TemporaryDirectory
from pathlib import Path
from sqlite3 import Error as SQLiteError

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.api.dependencies import current_user_id, require_local_mode
from app.api.errors import raise_api_error
from app.local_backup import export_database, local_database
from app.db.session import get_db
from app.services.personal_export import personal_export

router = APIRouter(prefix="/backups", tags=["backups"])


@router.get("/personal")
def download_personal_data(user_id: int = Depends(current_user_id), session: Session = Depends(get_db)) -> JSONResponse:
    return JSONResponse(jsonable_encoder(personal_export(session, user_id)), headers={
        "Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="yuelane-personal-data.json"',
    })


@router.post("/local", dependencies=[Depends(require_local_mode)])
def download_backup(_user_id: int = Depends(current_user_id)) -> FileResponse:
    temporary = TemporaryDirectory(prefix="yuelane-backup-")
    path = Path(temporary.name) / "yuelane-backup.db"
    try:
        export_database(local_database(), path)
    except (ValueError, OSError, SQLiteError):
        temporary.cleanup()
        raise_api_error(503, "backup_unavailable", "无法创建备份，请确认本地数据库已完成迁移。")
    return FileResponse(path, media_type="application/vnd.sqlite3", filename="yuelane-backup.db",
                        headers={"Cache-Control": "no-store"},
                        background=BackgroundTask(temporary.cleanup))
