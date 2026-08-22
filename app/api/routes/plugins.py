from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user, get_db
from app.api.schemas import EnablePluginRequest, PluginResponse
from app.database import crud
from app.database.models import User
from app.modules.manager import module_manager
from app.utils.exceptions import InsufficientDiamondsError, PluginError

router = APIRouter(prefix="/api/accounts/{account_id}/plugins", tags=["plugins"])


@router.get("", response_model=list[PluginResponse])
async def list_plugins(account_id: str, user: User = Depends(get_current_user), db=Depends(get_db)) -> list[PluginResponse]:
    plugins = await crud.list_plugins(db)
    return [PluginResponse.model_validate(p) for p in plugins]


@router.post("/enable")
async def enable_plugin(account_id: str, payload: EnablePluginRequest, user: User = Depends(get_current_user)) -> dict:
    try:
        await module_manager.enable(account_id, owner_user_id=user.id, slug=payload.slug, config=payload.config)
    except InsufficientDiamondsError as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    except PluginError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "enabled", "slug": payload.slug}


@router.post("/{slug}/disable")
async def disable_plugin(account_id: str, slug: str, user: User = Depends(get_current_user)) -> dict:
    await module_manager.disable(account_id, slug)
    return {"status": "disabled", "slug": slug}
