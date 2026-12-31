"""Admin report Pydantic schema."""

from pydantic import BaseModel


class AdminReportResponse(BaseModel):
    """Aggregated plantation management metrics for the admin dashboard."""

    total_labours: int
    total_farms: int
    attendance_records: int
    present_records: int
    total_payments: float
    paid_payments: int
    pending_payments: int
