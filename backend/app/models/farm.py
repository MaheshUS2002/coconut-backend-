"""Farm domain model."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class FarmModel:
    """Represents a row in the `farms` table."""

    id: int
    farm_name: str
    owner_name: str
    place: str | None
    advance_amount: float
    advance_date: str
    farm_picture: str | None = None
    created_at: datetime | None = None
