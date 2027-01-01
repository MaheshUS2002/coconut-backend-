"""Authentication, OTP registration, rate-limited login, logout, and password recovery routes."""

from fastapi import APIRouter, Depends, Request

from app.core.security import AuthenticatedUser, require_admin, require_any_user
from app.schemas.auth import (
    AdminLoginRequest,
    AdminRegisterRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LabourLoginRequest,
    LabourRegisterRequest,
    ResendOtpRequest,
    ResetPasswordRequest,
    TokenResponse,
    UnifiedLoginRequest,
    UserInfoResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
    VerifyRegistrationOtpRequest,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService
from app.services.responsibility_service import ResponsibilityService

router = APIRouter(prefix="/api", tags=["Authentication"])


@router.post("/auth/login", response_model=TokenResponse)
def unified_login(payload: UnifiedLoginRequest, request: Request) -> TokenResponse:
    """Rate-limited role-based login supporting email or mobile number."""
    client_ip = request.client.host if request.client else "local"
    return AuthService.login_unified(payload, client_ip=client_ip)


@router.post("/auth/logout", response_model=MessageResponse)
def logout(
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> dict[str, str]:
    """Revoke the current JWT session."""
    return AuthService.logout(current_user)


@router.post("/auth/verify-register-otp", response_model=MessageResponse)
def verify_registration_otp(payload: VerifyRegistrationOtpRequest) -> dict[str, str]:
    """Verify 6-digit email OTP to activate a newly registered user account."""
    return AuthService.verify_registration_otp(payload)


@router.post("/auth/resend-otp", response_model=MessageResponse)
def resend_otp(payload: ResendOtpRequest) -> dict[str, str]:
    """Resend a 6-digit OTP after the 60-second cooldown."""
    return AuthService.resend_otp(payload)


@router.post("/auth/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest) -> dict[str, str]:
    """Send a 6-digit password reset OTP to the user's email."""
    return AuthService.forgot_password(payload)


@router.post("/auth/verify-otp", response_model=VerifyOtpResponse)
def verify_otp(payload: VerifyOtpRequest) -> VerifyOtpResponse:
    """Verify the 6-digit reset OTP and issue a short-lived reset token."""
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
    public_role = "admin" if current_user.role == "admin" else "user"
    return UserInfoResponse(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        phone=current_user.phone,
        role=public_role,  # type: ignore[arg-type]
        allowed_screens=allowed_screens,
    )


@router.post("/admin/register", response_model=MessageResponse)
def register_admin(
    admin: AdminRegisterRequest,
    _current_admin: AuthenticatedUser = Depends(require_admin),
) -> dict[str, str]:
    """Create a new admin account (restricted to existing admins)."""
    return AuthService.register_admin(admin)


@router.post("/admin/login", response_model=TokenResponse)
def login_admin(admin: AdminLoginRequest, request: Request) -> TokenResponse:
    client_ip = request.client.host if request.client else "local"
    return AuthService.login_admin(admin, client_ip=client_ip)


@router.post("/labour/register", response_model=MessageResponse)
def register_labour(labour: LabourRegisterRequest) -> dict[str, str]:
    """Public user registration (always creates 'user', requires email OTP verification)."""
    return AuthService.register_labour(labour)


@router.post("/labour/login", response_model=TokenResponse)
def login_labour(labour: LabourLoginRequest, request: Request) -> TokenResponse:
    client_ip = request.client.host if request.client else "local"
    return AuthService.login_labour(labour, client_ip=client_ip)
