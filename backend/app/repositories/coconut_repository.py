"""Repository for coconut daily updates."""

from typing import Any

from app.core.database import get_cursor


class CoconutRepository:
    """SQL operations for the `coconut_daily_updates` table."""

    @staticmethod
    def exists_by_date(update_date: str) -> bool:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id FROM coconut_daily_updates WHERE update_date = %s",
                (update_date,),
            )
            return cursor.fetchone() is not None

    @staticmethod
    def create(
        update_date: str,
        coconut_amount: float,
        daily_expense: float,
        market_amount: float,
        day_profit: float,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO coconut_daily_updates "
                "(update_date, coconut_amount, daily_expense, market_amount, day_profit) "
                "VALUES (%s, %s, %s, %s, %s)",
                (update_date, coconut_amount, daily_expense, market_amount, day_profit),
            )

    @staticmethod
    def list_all() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, update_date, coconut_amount, daily_expense, market_amount, day_profit "
                "FROM coconut_daily_updates "
                "ORDER BY update_date DESC, id DESC"
            )
            return cursor.fetchall()
