"""Pydantic schemas for admin-managed user screen responsibilities and account status."""

from pydantic import BaseModel, Field, field_validator


VALID_SCREEN_KEYS = {
    "dashboard",
    "assistant",
    "profile",
    "my_work",
    "attendance",
    "salary",
    "advances",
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
    """User with their assigned screen permissions and account status."""

    id: int
    name: str
    email: str
    phone: str
    is_active: bool = True
    is_verified: bool = True
    allowed_screens: list[str]
    updated_by: str | None = None


class UpdateUserResponsibilitiesRequest(BaseModel):
    """Admin request to set allowed screens for a user."""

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


class UpdateUserStatusRequest(BaseModel):
    """Admin request to activate or deactivate a user account."""

    is_active: bool
