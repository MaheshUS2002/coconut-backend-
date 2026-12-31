"""Pydantic schemas for admin-managed user screen responsibilities."""

from pydantic import BaseModel, Field, field_validator


VALID_SCREEN_KEYS = {
    "dashboard",
    "my_work",
    "attendance",
    "salary",
    "advances",
    "assistant",
    "labours",
    "work_assignments",
    "payments",
    "farms",
    "vehicles",
    "coconut_updates",
    "reports",
    "responsibilities",
}


class ScreenDefinition(BaseModel):
    """Metadata describing a frontend screen."""

    key: str
    label: str
    description: str
    category: str


class UserResponsibilityItem(BaseModel):
    """User with their assigned screen permissions."""

    id: int
    name: str
    email: str
    phone: str
    allowed_screens: list[str]
    updated_by: str | None = None


class UpdateUserResponsibilitiesRequest(BaseModel):
    """Admin request to set allowed screens for a labour/user."""

    allowed_screens: list[str] = Field(..., min_length=1)

    @field_validator("allowed_screens")
    @classmethod
    def validate_screens(cls, screens: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(s.strip() for s in screens if s.strip()))
        if not cleaned:
            raise ValueError("At least one screen must be selected")
        invalid = [s for s in cleaned if s not in VALID_SCREEN_KEYS or s == "responsibilities"]
        if invalid:
            raise ValueError(
                f"Invalid or admin-only screen keys: {', '.join(invalid)}"
            )
        return cleaned
