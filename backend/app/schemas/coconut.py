"""Coconut daily update Pydantic schemas with validation."""

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import validate_iso_date


class CoconutDailyUpdateRequest(BaseModel):
    """Payload for recording a daily coconut market and profit update."""

    update_date: str
    coconut_amount: float = Field(..., ge=0)
    daily_expense: float = Field(..., ge=0)
    market_amount: float = Field(..., ge=0)

    @field_validator("update_date")
    @classmethod
    def check_update_date(cls, v: str) -> str:
        return validate_iso_date(v)
