"""Farm business logic service."""

from typing import Any

from app.core.exceptions import NotFoundError
from app.repositories.farm_repository import FarmRepository
from app.schemas.farm import FarmRequest


class FarmService:
    """Business logic for farm records."""

    @staticmethod
    def add_farm(payload: FarmRequest) -> dict[str, str]:
        FarmRepository.create(
            farm_name=payload.farm_name,
            owner_name=payload.owner_name,
            place=payload.place.strip(),
            advance_amount=payload.advance_amount,
            advance_date=payload.advance_date,
            farm_picture=payload.farm_picture,
        )
        return {"message": "Farm added successfully"}

    @staticmethod
    def list_farms() -> list[dict[str, Any]]:
        return FarmRepository.list_all()

    @staticmethod
    def edit_farm(farm_id: int, payload: FarmRequest) -> dict[str, str]:
        updated = FarmRepository.update(
            farm_id=farm_id,
            farm_name=payload.farm_name,
            owner_name=payload.owner_name,
            place=payload.place.strip(),
            advance_amount=payload.advance_amount,
            advance_date=payload.advance_date,
            farm_picture=payload.farm_picture,
        )
        if updated == 0:
            raise NotFoundError("Farm not found")
        return {"message": "Farm updated successfully"}

    @staticmethod
    def delete_farm(farm_id: int) -> dict[str, str]:
        deleted = FarmRepository.delete(farm_id)
        if deleted == 0:
            raise NotFoundError("Farm not found")
        return {"message": "Farm deleted successfully"}
