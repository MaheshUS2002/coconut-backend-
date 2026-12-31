"""Admin routes for farm management."""

from typing import Any
from fastapi import APIRouter, Depends

from app.core.security import require_admin
from app.schemas.common import MessageResponse
from app.schemas.farm import FarmRequest
from app.services.farm_service import FarmService

router = APIRouter(
    prefix="/api/admin/farms",
    tags=["Admin - Farms"],
    dependencies=[Depends(require_admin)],
)


@router.post("", response_model=MessageResponse)
def add_farm(farm: FarmRequest) -> dict[str, str]:
    return FarmService.add_farm(farm)


@router.get("")
def list_farms() -> list[dict[str, Any]]:
    return FarmService.list_farms()


@router.put("/{farm_id}", response_model=MessageResponse)
def edit_farm(farm_id: int, farm: FarmRequest) -> dict[str, str]:
    return FarmService.edit_farm(farm_id, farm)


@router.delete("/{farm_id}", response_model=MessageResponse)
def delete_farm(farm_id: int) -> dict[str, str]:
    return FarmService.delete_farm(farm_id)
