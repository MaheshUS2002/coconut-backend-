"""Authentication, OTP registration, role-based login, and forgot-password schemas."""

import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import (
    validate_email_address,
    validate_non_empty_text,
    validate_password_strength,
    validate_phone_number,
)


RoleLiteral = Literal["admin", "user", "labour"]
OtpPurposeLiteral = Literal["register", "reset"]


def validate_strong_password(value: str) -> str:
    """Require >=8 chars with at least one letter and one number."""
    validate_password_strength(value)
    if not re.search(r"[A-Za-z]", value) or not re.search(r"[0-9]", value):
        raise ValueError("Password must include at least one letter and one number")
    return value


class AdminRegisterRequest(BaseModel):
    """Admin creation payload (admin-only)."""

    name: str = Field(..., min_length=2, max_length=255)
    email: str
    phone: str = "9999999999"
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return validate_non_empty_text(v, "Name")

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return validate_phone_number(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_strong_password(v)


class LabourRegisterRequest(BaseModel):
    """User registration payload with password confirmation (always creates 'user')."""

    name: str = Field(..., min_length=2, max_length=255)
    email: str
    phone: str = ""
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return validate_non_empty_text(v, "Name")

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        if not v or not v.strip():
            return ""
        return validate_phone_number(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_strong_password(v)

    @model_validator(mode="after")
    def check_confirm(self) -> "LabourRegisterRequest":
        if self.confirm_password is not None and self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match")
        return self


class VerifyRegistrationOtpRequest(BaseModel):
    """Verify email OTP to activate a newly registered user account."""

    email: str
    otp: str = Field(..., min_length=6, max_length=6)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("otp")
    @classmethod
    def check_otp(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise ValueError("OTP must be a 6-digit numeric code")
        return cleaned


class ResendOtpRequest(BaseModel):
    """Resend a 6-digit OTP after the 60-second cooldown."""

    email: str
    purpose: OtpPurposeLiteral = "register"
    role: RoleLiteral = "user"

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)


class UnifiedLoginRequest(BaseModel):
    """Unified role-based login payload supporting email or phone identifier."""

    identifier: str = Field(..., description="Email address or phone number")
    password: str = Field(..., min_length=1, max_length=128)
    role: RoleLiteral | None = Field(default=None)

    @field_validator("identifier")
    @classmethod
    def check_identifier(cls, v: str) -> str:
        return validate_non_empty_text(v, "Email or phone")


class AdminLoginRequest(BaseModel):
    """Admin login payload."""

    email: str
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)


class LabourLoginRequest(BaseModel):
    """Labour/user login payload."""

    phone: str
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return validate_phone_number(v)


class ForgotPasswordRequest(BaseModel):
    """Request a password reset OTP."""

    email: str
    role: RoleLiteral = "user"

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)


class VerifyOtpRequest(BaseModel):
    """Verify a password reset OTP."""

    email: str
    role: RoleLiteral = "user"
    otp: str = Field(..., min_length=6, max_length=6)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("otp")
    @classmethod
    def check_otp(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise ValueError("OTP must be a 6-digit numeric code")
        return cleaned


class VerifyOtpResponse(BaseModel):
    """Response returned after verifying a reset OTP."""

    message: str
    reset_token: str


class ResetPasswordRequest(BaseModel):
    """Reset password using either a verified reset_token or a valid OTP."""

    email: str
    role: RoleLiteral = "user"
    otp: str | None = Field(default=None, min_length=6, max_length=6)
    reset_token: str | None = None
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_address(v)

    @field_validator("otp")
    @classmethod
    def check_otp(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise ValueError("OTP must be a 6-digit numeric code")
        return cleaned

    @field_validator("new_password", "confirm_password")
    @classmethod
    def check_passwords(cls, v: str) -> str:
        return validate_strong_password(v)

    @model_validator(mode="after")
    def validate_reset_payload(self) -> "ResetPasswordRequest":
        if not self.otp and not self.reset_token:
            raise ValueError("Either otp or reset_token must be provided")
        if self.new_password != self.confirm_password:
            raise ValueError("new_password and confirm_password do not match")
        return self


class ChangePasswordRequest(BaseModel):
    """Authenticated password change payload."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password", "confirm_password")
    @classmethod
    def check_passwords(cls, v: str) -> str:
        return validate_strong_password(v)

    @model_validator(mode="after")
    def validate_match(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("new_password and confirm_password do not match")
        if self.current_password == self.new_password:
            raise ValueError("New password must be different from the current password")
        return self


class UserInfoResponse(BaseModel):
    """Authenticated user profile summary."""

    id: int
    name: str
    email: str
    phone: str | None = None
    role: RoleLiteral
    allowed_screens: list[str] = Field(default_factory=list)


class TokenResponse(BaseModel):
    """Login response containing JWT access token and user role metadata."""

    access_token: str
    token_type: str = "bearer"
    role: RoleLiteral
    name: str
    email: str
    phone: str | None = None
    allowed_screens: list[str] = Field(default_factory=list)
