"""Coconut daily update domain model."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class CoconutDailyUpdateModel:
    """Represents a row in the `coconut_daily_updates` table."""

    id: int
    update_date: str
    coconut_amount: float
    daily_expense: float
    market_amount: float
    day_profit: float
    created_at: datetime | None = None
