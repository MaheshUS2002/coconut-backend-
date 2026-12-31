"""Vehicle and vehicle expense domain models."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class VehicleModel:
    """Represents a row in the `vehicles` table."""

    id: int
    vehicle_number: str
    vehicle_name: str | None
    owner_name: str | None
    insurance_pdf: str | None = None
    insurance_start_date: str | None = None
    insurance_close_date: str | None = None
    fc_pdf: str | None = None
    fc_start_date: str | None = None
    fc_close_date: str | None = None
    vehicle_picture: str | None = None
    created_at: datetime | None = None


@dataclass
class VehicleExpenseModel:
    """Represents a row in the `vehicle_expenses` table."""

    id: int
    vehicle_id: int
    expense_date: str
    expense_amount: float
    created_at: datetime | None = None
