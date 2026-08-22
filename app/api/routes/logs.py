from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import get_current_user, get_db
from app.api.schemas import LogEntryResponse
from app.database.models import AppLog, User

router = APIRouter(prefix="/api/logs", tags=["logs"])


@router.get("", response_model=list[LogEntryResponse])
async def get_logs(limit: int = 100, user: User = Depends(get_current_user), db=Depends(get_db)) -> list[LogEntryResponse]:
    result = await db.execute(select(AppLog).order_by(AppLog.created_at.desc()).limit(min(limit, 500)))
    rows = result.scalars().all()
    return [
        LogEntryResponse(level=r.level, source=r.source, message=r.message, created_at=r.created_at.isoformat())
        for r in rows
    ]
