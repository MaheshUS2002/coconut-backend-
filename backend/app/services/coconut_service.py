"""Coconut daily update business logic service."""

from typing import Any

from app.core.exceptions import ConflictError
from app.repositories.coconut_repository import CoconutRepository
from app.schemas.coconut import CoconutDailyUpdateRequest


class CoconutService:
    """Business logic for daily coconut market and profit updates."""

    @staticmethod
    def add_daily_update(payload: CoconutDailyUpdateRequest) -> dict[str, str]:
        if CoconutRepository.exists_by_date(payload.update_date):
            raise ConflictError("A daily update already exists for this date")
        day_profit = payload.market_amount - (payload.coconut_amount + payload.daily_expense)
        CoconutRepository.create(
            update_date=payload.update_date,
            coconut_amount=payload.coconut_amount,
            daily_expense=payload.daily_expense,
            market_amount=payload.market_amount,
            day_profit=day_profit,
        )
        return {"message": "Daily update saved successfully"}

    @staticmethod
    def list_daily_updates() -> list[dict[str, Any]]:
        records = CoconutRepository.list_all()
        return [
            {
                **record,
                "coconut_amount": float(record["coconut_amount"]),
                "daily_expense": float(record["daily_expense"]),
                "market_amount": float(record["market_amount"]),
                "day_profit": float(record["day_profit"]),
            }
            for record in records
        ]
