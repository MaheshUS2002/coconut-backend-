"""Labour, work assignment, attendance, salary, and advance Pydantic schemas."""

from typing import Literal
from pydantic import BaseModel, Field, field_validator

from app.schemas.common import (
    validate_email_address,
    validate_iso_date,
    validate_non_empty_text,
    validate_password_strength,
    validate_phone_number,
)


WorkTypeLiteral = Literal["Tree Climber", "Coconut Loader"]
AttendanceStatusLiteral = Literal["Present", "Absent", "Half Day"]
TransactionTypeLiteral = Literal["Credited", "Debited"]


class LabourAdminUpdateRequest(BaseModel):
    """Admin update payload for a labour account."""

    name: str = Field(..., min_length=2, max_length=255)
    phone: str
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return validate_non_empty_text(v, "Name")

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return validate_phone_number(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_strength(v)


class LabourMailRequest(BaseModel):
    """Payload for sending a reminder email to a labour."""

    email: str

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)


class LabourProfileUpdateRequest(BaseModel):
    """Payload for updating labour profile picture and assigned work."""

    email: str
    profile_picture: str = ""
    assigned_work: str = ""

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)


class WorkAssignmentRequest(BaseModel):
    """Payload for assigning work to a labour."""

    email: str
    work_type: WorkTypeLiteral
    work_date: str
    location: str = Field(default="", max_length=255)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("work_date")
    @classmethod
    def check_date(cls, v: str) -> str:
        return validate_iso_date(v)


class LabourAttendanceRequest(BaseModel):
    """Payload for recording labour attendance."""

    email: str
    attendance_date: str
    work_type: WorkTypeLiteral
    status: AttendanceStatusLiteral = "Present"

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("attendance_date")
    @classmethod
    def check_date(cls, v: str) -> str:
        return validate_iso_date(v)


class LabourSalaryRequest(BaseModel):
    """Payload for recording a labour salary or expense transaction."""

    email: str
    amount: float = Field(..., ge=0)
    payment_date: str
    status: str = Field(default="Paid", min_length=1, max_length=20)
    transaction_type: str = "Credited"
    note: str = Field(default="", max_length=255)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("payment_date")
    @classmethod
    def check_date(cls, v: str) -> str:
        return validate_iso_date(v)

    @field_validator("transaction_type")
    @classmethod
    def check_transaction_type(cls, v: str) -> str:
        normalized = v.strip().title()
        if normalized not in {"Credited", "Debited"}:
            raise ValueError("Transaction type must be Credited or Debited")
        return normalized


class LabourAdvanceRequest(BaseModel):
    """Payload for recording a labour advance."""

    email: str
    amount: float = Field(..., ge=0)
    advance_date: str
    advance_time: str = Field(..., min_length=1, max_length=20)
    note: str = Field(default="", max_length=255)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("advance_date")
    @classmethod
    def check_date(cls, v: str) -> str:
        return validate_iso_date(v)

    @field_validator("advance_time")
    @classmethod
    def check_time(cls, v: str) -> str:
        return validate_non_empty_text(v, "Advance time")
