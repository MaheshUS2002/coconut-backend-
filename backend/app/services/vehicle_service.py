"""Vehicle and vehicle expense business logic service."""

import base64
from typing import Any

from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.repositories.vehicle_repository import VehicleExpenseRepository, VehicleRepository
from app.schemas.vehicle import (
    VehicleExpenseIdsRequest,
    VehicleExpenseRequest,
    VehicleRequest,
)


class VehicleService:
    """Business logic for vehicles, documents, and expenses."""

    @staticmethod
    def add_vehicle(payload: VehicleRequest) -> dict[str, str]:
        if VehicleRepository.exists_by_number(payload.vehicle_number):
            raise ConflictError("Vehicle number already exists")
        VehicleRepository.create(
            vehicle_name=payload.vehicle_name,
            vehicle_number=payload.vehicle_number,
            owner_name=payload.owner_name,
            insurance_pdf=payload.insurance_pdf,
            insurance_start_date=payload.insurance_start_date,
            insurance_close_date=payload.insurance_close_date,
            fc_pdf=payload.fc_pdf,
            fc_start_date=payload.fc_start_date,
            fc_close_date=payload.fc_close_date,
            vehicle_picture=payload.vehicle_picture,
        )
        return {
            "message": "Vehicle added successfully",
            "vehicle_number": payload.vehicle_number,
        }

    @staticmethod
    def list_vehicles() -> list[dict[str, Any]]:
        return VehicleRepository.list_all()

    @staticmethod
    def edit_vehicle(vehicle_id: int, payload: VehicleRequest) -> dict[str, str]:
        if VehicleRepository.exists_by_number(payload.vehicle_number, exclude_id=vehicle_id):
            raise ConflictError("Vehicle number already exists")
        updated = VehicleRepository.update(
            vehicle_id=vehicle_id,
            vehicle_name=payload.vehicle_name,
            vehicle_number=payload.vehicle_number,
            owner_name=payload.owner_name,
            insurance_pdf=payload.insurance_pdf,
            insurance_start_date=payload.insurance_start_date,
            insurance_close_date=payload.insurance_close_date,
            fc_pdf=payload.fc_pdf,
            fc_start_date=payload.fc_start_date,
            fc_close_date=payload.fc_close_date,
            vehicle_picture=payload.vehicle_picture,
        )
        if updated == 0:
            raise NotFoundError("Vehicle not found")
        return {"message": "Vehicle updated successfully"}

    @staticmethod
    def delete_vehicle(vehicle_id: int) -> dict[str, str]:
        deleted = VehicleRepository.delete(vehicle_id)
        if deleted == 0:
            raise NotFoundError("Vehicle not found")
        return {"message": "Vehicle deleted successfully"}

    @staticmethod
    def get_vehicle_pdf_bytes(vehicle_id: int, document_field: str) -> bytes:
        pdf_data = VehicleRepository.get_document(vehicle_id, document_field)
        if not pdf_data:
            raise NotFoundError("PDF not found")
        if "," in pdf_data:
            pdf_data = pdf_data.split(",", 1)[1]
        try:
            return base64.b64decode(pdf_data)
        except Exception as exc:
            raise AppException(detail="Unable to read saved PDF", status_code=500) from exc

    @staticmethod
    def add_expense(payload: VehicleExpenseRequest) -> dict[str, str]:
        if VehicleRepository.get_by_id(payload.vehicle_id) is None:
            raise NotFoundError("Vehicle not found")
        VehicleExpenseRepository.create(
            vehicle_id=payload.vehicle_id,
            expense_date=payload.expense_date,
            expense_amount=payload.expense_amount,
        )
        return {"message": "Vehicle expense saved successfully"}

    @staticmethod
    def list_expenses(vehicle_id: int) -> list[dict[str, Any]]:
        records = VehicleExpenseRepository.list_by_vehicle(vehicle_id)
        return [
            {**record, "expense_amount": float(record["expense_amount"])}
            for record in records
        ]

    @staticmethod
    def delete_expense(expense_id: int) -> dict[str, str]:
        deleted = VehicleExpenseRepository.delete(expense_id)
        if deleted == 0:
            raise NotFoundError("Vehicle expense not found")
        return {"message": "Vehicle expense deleted successfully"}

    @staticmethod
    def delete_selected_expenses(payload: VehicleExpenseIdsRequest) -> dict[str, str]:
        deleted_count = VehicleExpenseRepository.delete_many(payload.expense_ids)
        return {"message": f"{deleted_count} vehicle expenses deleted successfully"}
