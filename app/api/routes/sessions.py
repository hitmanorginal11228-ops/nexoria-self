from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.api.schemas import (
    AccountResponse,
    RequestCodeRequest,
    RequestCodeResponse,
    SubmitCodeRequest,
)
from app.database.models import TelegramAccount, User
from app.telegram.auth import telegram_auth_service
from app.telegram.client_manager import client_manager
from app.utils.exceptions import AuthenticationError

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("/request-code", response_model=RequestCodeResponse)
async def request_code(payload: RequestCodeRequest, user: User = Depends(get_current_user)) -> RequestCodeResponse:
    login_id = await telegram_auth_service.request_code(owner_id=user.id, phone_number=payload.phone_number)
    return RequestCodeResponse(login_id=login_id)


@router.post("/submit-code", response_model=AccountResponse)
async def submit_code(payload: SubmitCodeRequest, user: User = Depends(get_current_user)) -> AccountResponse:
    try:
        account = await telegram_auth_service.submit_code(
            login_id=payload.login_id, code=payload.code, password=payload.password,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return AccountResponse.model_validate(account)


@router.get("", response_model=list[AccountResponse])
async def list_accounts(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[AccountResponse]:
    result = await db.execute(select(TelegramAccount).where(TelegramAccount.owner_id == user.id))
    return [AccountResponse.model_validate(a) for a in result.scalars().all()]


@router.post("/{account_id}/disconnect")
async def disconnect_account(account_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(
        select(TelegramAccount).where(TelegramAccount.id == account_id, TelegramAccount.owner_id == user.id)
    )
    account = result.scalar_one_or_none()
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")

    await client_manager.disconnect(account_id)
    account.is_connected = False
    return {"status": "disconnected"}
