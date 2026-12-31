"""Vehicle and vehicle expense Pydantic schemas with validation."""

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import validate_iso_date, validate_non_empty_text


class VehicleRequest(BaseModel):
    """Payload for creating or updating a vehicle record."""

    vehicle_name: str = Field(..., min_length=1, max_length=255)
    vehicle_number: str = Field(..., min_length=1, max_length=50)
    owner_name: str = Field(..., min_length=1, max_length=255)
    insurance_pdf: str = ""
    insurance_start_date: str = ""
    insurance_close_date: str = ""
    fc_pdf: str = ""
    fc_start_date: str = ""
    fc_close_date: str = ""
    vehicle_picture: str = ""

    @field_validator("vehicle_name")
    @classmethod
    def check_vehicle_name(cls, v: str) -> str:
        return validate_non_empty_text(v, "Vehicle name")

    @field_validator("vehicle_number")
    @classmethod
    def check_vehicle_number(cls, v: str) -> str:
        return validate_non_empty_text(v, "Vehicle number").upper()

    @field_validator("owner_name")
    @classmethod
    def check_owner_name(cls, v: str) -> str:
        return validate_non_empty_text(v, "Owner name")

    @field_validator(
        "insurance_start_date",
        "insurance_close_date",
        "fc_start_date",
        "fc_close_date",
    )
    @classmethod
    def check_optional_dates(cls, v: str) -> str:
        return validate_iso_date(v, allow_empty=True)

    @model_validator(mode="after")
    def validate_date_ranges(self) -> "VehicleRequest":
        if (
            self.insurance_start_date
            and self.insurance_close_date
            and self.insurance_close_date < self.insurance_start_date
        ):
            raise ValueError("Insurance close date cannot be before insurance start date")
        if (
            self.fc_start_date
            and self.fc_close_date
            and self.fc_close_date < self.fc_start_date
        ):
            raise ValueError("FC close date cannot be before FC start date")
        return self


class VehicleExpenseRequest(BaseModel):
    """Payload for recording a vehicle expense."""

    vehicle_id: int = Field(..., gt=0)
    expense_date: str
    expense_amount: float = Field(..., ge=0)

    @field_validator("expense_date")
    @classmethod
    def check_expense_date(cls, v: str) -> str:
        return validate_iso_date(v)


class VehicleExpenseIdsRequest(BaseModel):
    """Payload for bulk-deleting selected vehicle expenses."""

    expense_ids: list[int] = Field(..., min_length=1)

    @field_validator("expense_ids")
    @classmethod
    def check_ids(cls, ids: list[int]) -> list[int]:
        unique_ids = list(dict.fromkeys(ids))
        if any(item <= 0 for item in unique_ids):
            raise ValueError("All expense IDs must be positive integers")
        return unique_ids
