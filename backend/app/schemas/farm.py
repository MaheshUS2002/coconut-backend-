"""Farm Pydantic schemas with validation."""

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import validate_iso_date, validate_non_empty_text


class FarmRequest(BaseModel):
    """Payload for creating or updating a farm record."""

    farm_name: str = Field(..., min_length=1, max_length=255)
    owner_name: str = Field(..., min_length=1, max_length=255)
    place: str = Field(default="", max_length=255)
    advance_amount: float = Field(..., ge=0)
    advance_date: str
    farm_picture: str = ""

    @field_validator("farm_name")
    @classmethod
    def check_farm_name(cls, v: str) -> str:
        return validate_non_empty_text(v, "Farm name")

    @field_validator("owner_name")
    @classmethod
    def check_owner_name(cls, v: str) -> str:
        return validate_non_empty_text(v, "Owner name")

    @field_validator("advance_date")
    @classmethod
    def check_advance_date(cls, v: str) -> str:
        return validate_iso_date(v)
