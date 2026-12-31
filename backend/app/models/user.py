"""User, role, and password reset domain models."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    """Supported application roles."""

    ADMIN = "admin"
    LABOUR = "labour"


@dataclass
class AdminModel:
    """Represents a row in the `admins` table."""

    id: int
    name: str
    email: str
    phone: str
    password_hash: str
    password_salt: str


@dataclass
class LabourModel:
    """Represents a row in the `labours` table."""

    id: int
    name: str
    email: str
    phone: str
    password_hash: str
    password_salt: str
    password_plain: str | None = None
    profile_picture: str | None = None
    assigned_work: str | None = None


@dataclass
class PasswordResetTokenModel:
    """Represents a row in the `password_reset_tokens` table."""

    id: int
    email: str
    role: str
    otp_hash: str
    reset_token_hash: str | None
    expires_at: datetime
    used: bool
    created_at: datetime | None = None
