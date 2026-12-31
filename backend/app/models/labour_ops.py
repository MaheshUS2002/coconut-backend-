"""Labour operations domain models (work, attendance, salary, advances)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class WorkAssignmentModel:
    """Represents a row in the `work_assignments` table."""

    id: int
    labour_email: str
    work_type: str
    work_date: str
    location: str | None = None
    created_at: datetime | None = None


@dataclass
class LabourAttendanceModel:
    """Represents a row in the `labour_attendance` table."""

    id: int
    labour_email: str
    attendance_date: str
    work_type: str
    status: str


@dataclass
class LabourSalaryModel:
    """Represents a row in the `labour_salaries` table."""

    id: int
    labour_email: str
    amount: float
    payment_date: str
    status: str
    transaction_type: str = "Credited"
    note: str | None = None
    created_at: datetime | None = None


@dataclass
class LabourAdvanceModel:
    """Represents a row in the `labour_advances` table."""

    id: int
    labour_email: str
    amount: float
    advance_date: str
    advance_time: str
    note: str | None = None
    created_at: datetime | None = None
