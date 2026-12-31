"""Repositories for vehicles and vehicle expenses."""

from typing import Any

from app.core.database import get_cursor


class VehicleRepository:
    """SQL operations for the `vehicles` table."""

    @staticmethod
    def exists_by_number(vehicle_number: str, exclude_id: int | None = None) -> bool:
        with get_cursor() as cursor:
            if exclude_id is None:
                cursor.execute(
                    "SELECT id FROM vehicles WHERE vehicle_number = %s",
                    (vehicle_number,),
                )
            else:
                cursor.execute(
                    "SELECT id FROM vehicles WHERE vehicle_number = %s AND id <> %s",
                    (vehicle_number, exclude_id),
                )
            return cursor.fetchone() is not None

    @staticmethod
    def get_by_id(vehicle_id: int) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute("SELECT id FROM vehicles WHERE id = %s", (vehicle_id,))
            return cursor.fetchone()

    @staticmethod
    def create(
        vehicle_name: str,
        vehicle_number: str,
        owner_name: str,
        insurance_pdf: str,
        insurance_start_date: str,
        insurance_close_date: str,
        fc_pdf: str,
        fc_start_date: str,
        fc_close_date: str,
        vehicle_picture: str,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO vehicles "
                "(vehicle_name, vehicle_number, owner_name, insurance_pdf, insurance_start_date, "
                "insurance_close_date, fc_pdf, fc_start_date, fc_close_date, vehicle_picture) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    vehicle_name,
                    vehicle_number,
                    owner_name,
                    insurance_pdf,
                    insurance_start_date,
                    insurance_close_date,
                    fc_pdf,
                    fc_start_date,
                    fc_close_date,
                    vehicle_picture,
                ),
            )

    @staticmethod
    def list_all() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, vehicle_name, vehicle_number, owner_name, insurance_pdf, "
                "insurance_start_date, insurance_close_date, fc_pdf, fc_start_date, "
                "fc_close_date, vehicle_picture, created_at "
                "FROM vehicles ORDER BY id DESC"
            )
            return cursor.fetchall()

    @staticmethod
    def update(
        vehicle_id: int,
        vehicle_name: str,
        vehicle_number: str,
        owner_name: str,
        insurance_pdf: str,
        insurance_start_date: str,
        insurance_close_date: str,
        fc_pdf: str,
        fc_start_date: str,
        fc_close_date: str,
        vehicle_picture: str,
    ) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE vehicles SET vehicle_name=%s, vehicle_number=%s, owner_name=%s, "
                "insurance_pdf=%s, insurance_start_date=%s, insurance_close_date=%s, "
                "fc_pdf=%s, fc_start_date=%s, fc_close_date=%s, vehicle_picture=%s "
                "WHERE id=%s",
                (
                    vehicle_name,
                    vehicle_number,
                    owner_name,
                    insurance_pdf,
                    insurance_start_date,
                    insurance_close_date,
                    fc_pdf,
                    fc_start_date,
                    fc_close_date,
                    vehicle_picture,
                    vehicle_id,
                ),
            )
            return cursor.rowcount

    @staticmethod
    def delete(vehicle_id: int) -> int:
        with get_cursor() as cursor:
            cursor.execute("DELETE FROM vehicles WHERE id = %s", (vehicle_id,))
            return cursor.rowcount

    @staticmethod
    def get_document(vehicle_id: int, document_field: str) -> str | None:
        if document_field not in {"insurance_pdf", "fc_pdf"}:
            raise ValueError("Invalid document field")
        with get_cursor() as cursor:
            cursor.execute(
                f"SELECT {document_field} FROM vehicles WHERE id = %s",
                (vehicle_id,),
            )
            record = cursor.fetchone()
            return record.get(document_field) if record else None


class VehicleExpenseRepository:
    """SQL operations for the `vehicle_expenses` table."""

    @staticmethod
    def create(vehicle_id: int, expense_date: str, expense_amount: float) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO vehicle_expenses (vehicle_id, expense_date, expense_amount) "
                "VALUES (%s, %s, %s)",
                (vehicle_id, expense_date, expense_amount),
            )

    @staticmethod
    def list_by_vehicle(vehicle_id: int) -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT ve.id, ve.vehicle_id, ve.expense_date, ve.expense_amount, "
                "v.vehicle_name, v.vehicle_number "
                "FROM vehicle_expenses ve "
                "JOIN vehicles v ON v.id = ve.vehicle_id "
                "WHERE ve.vehicle_id = %s "
                "ORDER BY ve.expense_date DESC, ve.id DESC",
                (vehicle_id,),
            )
            return cursor.fetchall()

    @staticmethod
    def delete(expense_id: int) -> int:
        with get_cursor() as cursor:
            cursor.execute("DELETE FROM vehicle_expenses WHERE id = %s", (expense_id,))
            return cursor.rowcount

    @staticmethod
    def delete_many(expense_ids: list[int]) -> int:
        with get_cursor() as cursor:
            placeholders = ", ".join(["%s"] * len(expense_ids))
            cursor.execute(
                f"DELETE FROM vehicle_expenses WHERE id IN ({placeholders})",
                tuple(expense_ids),
            )
            return cursor.rowcount
