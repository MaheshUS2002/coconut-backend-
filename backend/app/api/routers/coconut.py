"""Admin routes for coconut daily updates."""

from typing import Any
from fastapi import APIRouter, Depends

from app.core.security import require_admin
from app.schemas.coconut import CoconutDailyUpdateRequest
from app.schemas.common import MessageResponse
from app.services.coconut_service import CoconutService

router = APIRouter(
    prefix="/api/admin/coconut-daily-updates",
    tags=["Admin - Coconut Daily Updates"],
    dependencies=[Depends(require_admin)],
)


@router.post("", response_model=MessageResponse)
def add_coconut_daily_update(update: CoconutDailyUpdateRequest) -> dict[str, str]:
    return CoconutService.add_daily_update(update)


@router.get("")
def list_coconut_daily_updates() -> list[dict[str, Any]]:
    return CoconutService.list_daily_updates()
