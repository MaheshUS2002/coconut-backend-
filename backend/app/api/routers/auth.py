"""Authentication, role-based login, and forgot-password routes."""

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_any_user
from app.schemas.auth import (
    AdminLoginRequest,
    AdminRegisterRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LabourLoginRequest,
    LabourRegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UnifiedLoginRequest,
    UserInfoResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService
from app.services.responsibility_service import ResponsibilityService

router = APIRouter(prefix="/api", tags=["Authentication"])


@router.post("/auth/login", response_model=TokenResponse)
def unified_login(payload: UnifiedLoginRequest) -> TokenResponse:
    """Role-based login supporting email/phone and explicit or auto-detected role."""
    return AuthService.login_unified(payload)


@router.post("/auth/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest) -> dict[str, str]:
    """Send a 6-digit password reset OTP to the user's email."""
    return AuthService.forgot_password(payload)


@router.post("/auth/verify-otp", response_model=VerifyOtpResponse)
def verify_otp(payload: VerifyOtpRequest) -> VerifyOtpResponse:
    """Verify the 6-digit OTP and issue a short-lived reset token."""
    return AuthService.verify_reset_otp(payload)


@router.post("/auth/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest) -> dict[str, str]:
    """Reset the user's password using a verified reset token or OTP."""
    return AuthService.reset_password(payload)


@router.post("/auth/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> dict[str, str]:
    """Change the password for the currently authenticated user."""
    return AuthService.change_password(current_user, payload)


@router.get("/auth/me", response_model=UserInfoResponse)
def get_me(
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> UserInfoResponse:
    """Return the authenticated user's profile, role, and allowed screens."""
    allowed_screens = ResponsibilityService.get_allowed_screens_for_user(
        current_user.role, current_user.email
    )
    return UserInfoResponse(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        phone=current_user.phone,
        role=current_user.role,  # type: ignore[arg-type]
        allowed_screens=allowed_screens,
    )


@router.post("/admin/register", response_model=MessageResponse)
def register_admin(admin: AdminRegisterRequest) -> dict[str, str]:
    return AuthService.register_admin(admin)


@router.post("/admin/login", response_model=TokenResponse)
def login_admin(admin: AdminLoginRequest) -> TokenResponse:
    return AuthService.login_admin(admin)


@router.post("/labour/register", response_model=MessageResponse)
def register_labour(labour: LabourRegisterRequest) -> dict[str, str]:
    return AuthService.register_labour(labour)


@router.post("/labour/login", response_model=TokenResponse)
def login_labour(labour: LabourLoginRequest) -> TokenResponse:
    return AuthService.login_labour(labour)
