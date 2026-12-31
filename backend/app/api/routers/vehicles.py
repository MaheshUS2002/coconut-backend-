"""Admin routes for vehicle and vehicle expense management."""

from typing import Any
from fastapi import APIRouter, Depends, Response

from app.core.security import require_admin
from app.schemas.common import MessageResponse
from app.schemas.vehicle import (
    VehicleExpenseIdsRequest,
    VehicleExpenseRequest,
    VehicleRequest,
)
from app.services.vehicle_service import VehicleService

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin - Vehicles"],
    dependencies=[Depends(require_admin)],
)


@router.post("/vehicles")
def add_vehicle(vehicle: VehicleRequest) -> dict[str, str]:
    return VehicleService.add_vehicle(vehicle)


@router.get("/vehicles")
def list_vehicles() -> list[dict[str, Any]]:
    return VehicleService.list_vehicles()


@router.put("/vehicles/{vehicle_id}", response_model=MessageResponse)
def edit_vehicle(vehicle_id: int, vehicle: VehicleRequest) -> dict[str, str]:
    return VehicleService.edit_vehicle(vehicle_id, vehicle)


@router.delete("/vehicles/{vehicle_id}", response_model=MessageResponse)
def delete_vehicle(vehicle_id: int) -> dict[str, str]:
    return VehicleService.delete_vehicle(vehicle_id)


@router.get("/vehicles/{vehicle_id}/insurance-pdf")
def get_vehicle_insurance_pdf(vehicle_id: int) -> Response:
    pdf_bytes = VehicleService.get_vehicle_pdf_bytes(vehicle_id, "insurance_pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@router.get("/vehicles/{vehicle_id}/fc-pdf")
def get_vehicle_fc_pdf(vehicle_id: int) -> Response:
    pdf_bytes = VehicleService.get_vehicle_pdf_bytes(vehicle_id, "fc_pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@router.post("/vehicle-expenses", response_model=MessageResponse)
def add_vehicle_expense(expense: VehicleExpenseRequest) -> dict[str, str]:
    return VehicleService.add_expense(expense)


@router.get("/vehicle-expenses")
def list_vehicle_expenses(vehicle_id: int) -> list[dict[str, Any]]:
    return VehicleService.list_expenses(vehicle_id)


@router.delete("/vehicle-expenses/{expense_id}", response_model=MessageResponse)
def delete_vehicle_expense(expense_id: int) -> dict[str, str]:
    return VehicleService.delete_expense(expense_id)


@router.post("/vehicle-expenses/delete-selected", response_model=MessageResponse)
def delete_selected_vehicle_expenses(
    selection: VehicleExpenseIdsRequest,
) -> dict[str, str]:
    return VehicleService.delete_selected_expenses(selection)
