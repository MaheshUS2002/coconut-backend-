"""Repository for farm records."""

from typing import Any

from app.core.database import get_cursor


class FarmRepository:
    """SQL operations for the `farms` table."""

    @staticmethod
    def create(
        farm_name: str,
        owner_name: str,
        place: str,
        advance_amount: float,
        advance_date: str,
        farm_picture: str,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO farms "
                "(farm_name, owner_name, place, advance_amount, advance_date, farm_picture) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (farm_name, owner_name, place, advance_amount, advance_date, farm_picture),
            )

    @staticmethod
    def list_all() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, farm_name, owner_name, place, advance_amount, advance_date, farm_picture "
                "FROM farms ORDER BY id DESC"
            )
            return cursor.fetchall()

    @staticmethod
    def update(
        farm_id: int,
        farm_name: str,
        owner_name: str,
        place: str,
        advance_amount: float,
        advance_date: str,
        farm_picture: str,
    ) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE farms SET farm_name=%s, owner_name=%s, place=%s, advance_amount=%s, "
                "advance_date=%s, farm_picture=%s WHERE id=%s",
                (farm_name, owner_name, place, advance_amount, advance_date, farm_picture, farm_id),
            )
            return cursor.rowcount

    @staticmethod
    def delete(farm_id: int) -> int:
        with get_cursor() as cursor:
            cursor.execute("DELETE FROM farms WHERE id=%s", (farm_id,))
            return cursor.rowcount
