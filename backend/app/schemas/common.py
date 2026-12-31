"""Shared Pydantic response schemas and reusable field validators."""

from datetime import datetime
import re
from pydantic import BaseModel

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^\+?[0-9]{7,15}$")


def validate_email_address(value: str) -> str:
    """Normalize and validate an email address."""
    cleaned = value.strip().lower()
    if not cleaned or not EMAIL_REGEX.match(cleaned):
        raise ValueError("Invalid email address format")
    return cleaned


def validate_phone_number(value: str) -> str:
    """Normalize and validate a phone number (7 to 15 digits, optional leading +)."""
    cleaned = value.strip().replace(" ", "").replace("-", "")
    if not cleaned or not PHONE_REGEX.match(cleaned):
        raise ValueError("Phone number must contain 7 to 15 digits")
    return cleaned


def validate_non_empty_text(value: str, field_name: str) -> str:
    """Strip whitespace and ensure the text is non-empty."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required and cannot be blank")
    return cleaned


def validate_password_strength(value: str) -> str:
    """Ensure password meets minimum length and is not blank."""
    if not value or len(value) < 8:
        raise ValueError("Password must contain at least 8 characters")
    if value.strip() == "":
        raise ValueError("Password cannot be only whitespace")
    return value


def validate_iso_date(value: str, allow_empty: bool = False) -> str:
    """Validate YYYY-MM-DD date string."""
    cleaned = value.strip()
    if not cleaned:
        if allow_empty:
            return ""
        raise ValueError("Date is required in YYYY-MM-DD format")
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("Date must be in YYYY-MM-DD format") from exc
    return cleaned


class MessageResponse(BaseModel):
    """Standard operation message response."""

    message: str


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
