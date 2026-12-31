"""Authentication, role-based login, and forgot-password business logic."""

from datetime import datetime, timedelta
import secrets

from app.core.config import settings
from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.core.security import (
    AuthenticatedUser,
    create_access_token,
    generate_otp,
    hash_password,
    hash_token,
    verify_password,
)
from app.repositories.user_repository import (
    AdminRepository,
    IntegrityError,
    LabourRepository,
    PasswordResetRepository,
)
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
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.services.email_service import EmailService
from app.services.responsibility_service import ResponsibilityService


class AuthService:
    """Handles registration, role-based login, and password recovery."""

    @staticmethod
    def register_admin(payload: AdminRegisterRequest) -> dict[str, str]:
        password_hash, password_salt = hash_password(payload.password)
        try:
            AdminRepository.create(
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                password_hash=password_hash,
                password_salt=password_salt,
            )
        except IntegrityError as exc:
            raise ConflictError("An admin with this email already exists") from exc
        return {"message": "Admin registration successful"}

    @staticmethod
    def register_labour(payload: LabourRegisterRequest) -> dict[str, str]:
        password_hash, password_salt = hash_password(payload.password)
        try:
            LabourRepository.create(
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                password_hash=password_hash,
                password_salt=password_salt,
                password_plain=payload.password,
            )
        except IntegrityError as exc:
            raise ConflictError("A labour with this email already exists") from exc
        return {"message": "Labour registration successful"}

    @staticmethod
    def _build_token_response(record: dict, role: str) -> TokenResponse:
        token = create_access_token(
            subject=record["id"],
            role=role,
            email=record["email"],
            name=record["name"],
            phone=record.get("phone"),
        )
        allowed_screens = ResponsibilityService.get_allowed_screens_for_user(
            role, record["email"]
        )
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            role=role,  # type: ignore[arg-type]
            name=record["name"],
            email=record["email"],
            phone=record.get("phone"),
            allowed_screens=allowed_screens,
        )

    @classmethod
    def login_admin(cls, payload: AdminLoginRequest) -> TokenResponse:
        record = AdminRepository.get_by_email(payload.email)
        if record is None or not verify_password(
            payload.password, record["password_hash"], record["password_salt"]
        ):
            raise UnauthorizedError("Invalid email or password")
        return cls._build_token_response(record, "admin")

    @classmethod
    def login_labour(cls, payload: LabourLoginRequest) -> TokenResponse:
        record = LabourRepository.get_by_phone(payload.phone)
        if record is None or not verify_password(
            payload.password, record["password_hash"], record["password_salt"]
        ):
            raise UnauthorizedError("Invalid phone number or password")
        return cls._build_token_response(record, "labour")

    @classmethod
    def login_unified(cls, payload: UnifiedLoginRequest) -> TokenResponse:
        identifier = payload.identifier.strip()
        is_email = "@" in identifier
        normalized_email = identifier.lower()
        normalized_phone = identifier.replace(" ", "").replace("-", "")

        if payload.role == "admin":
            record = AdminRepository.get_by_email(normalized_email)
            if record is None or not verify_password(
                payload.password, record["password_hash"], record["password_salt"]
            ):
                raise UnauthorizedError("Invalid admin credentials")
            return cls._build_token_response(record, "admin")

        if payload.role == "labour":
            record = (
                LabourRepository.get_by_email(normalized_email)
                if is_email
                else LabourRepository.get_by_phone(normalized_phone)
            )
            if record is None or not verify_password(
                payload.password, record["password_hash"], record["password_salt"]
            ):
                raise UnauthorizedError("Invalid labour credentials")
            return cls._build_token_response(record, "labour")

        # Auto-detect role when role is omitted
        if is_email:
            admin_record = AdminRepository.get_by_email(normalized_email)
            if admin_record is not None and verify_password(
                payload.password,
                admin_record["password_hash"],
                admin_record["password_salt"],
            ):
                return cls._build_token_response(admin_record, "admin")

            labour_record = LabourRepository.get_by_email(normalized_email)
            if labour_record is not None and verify_password(
                payload.password,
                labour_record["password_hash"],
                labour_record["password_salt"],
            ):
                return cls._build_token_response(labour_record, "labour")
        else:
            labour_record = LabourRepository.get_by_phone(normalized_phone)
            if labour_record is not None and verify_password(
                payload.password,
                labour_record["password_hash"],
                labour_record["password_salt"],
            ):
                return cls._build_token_response(labour_record, "labour")

        raise UnauthorizedError("Invalid credentials")

    @staticmethod
    def forgot_password(payload: ForgotPasswordRequest) -> dict[str, str]:
        user = (
            AdminRepository.get_by_email(payload.email)
            if payload.role == "admin"
            else LabourRepository.get_by_email(payload.email)
        )
        generic_message = (
            "If an account with that email exists, a password reset OTP has been sent."
        )
        if user is None:
            return {"message": generic_message}

        otp = generate_otp(6)
        expires_at = datetime.utcnow() + timedelta(
            minutes=settings.PASSWORD_RESET_OTP_EXPIRE_MINUTES
        )
        PasswordResetRepository.invalidate_active_tokens(payload.email, payload.role)
        PasswordResetRepository.create_token(
            email=payload.email,
            role=payload.role,
            otp_hash=hash_token(otp),
            expires_at=expires_at,
        )
        EmailService.send_password_reset_otp(
            recipient=payload.email,
            otp=otp,
            role=payload.role,
            expire_minutes=settings.PASSWORD_RESET_OTP_EXPIRE_MINUTES,
        )
        return {"message": generic_message}

    @staticmethod
    def verify_reset_otp(payload: VerifyOtpRequest) -> VerifyOtpResponse:
        record = PasswordResetRepository.get_latest_valid_token(payload.email, payload.role)
        if record is None:
            raise BadRequestError("Invalid or expired OTP")
        if datetime.utcnow() > record["expires_at"]:
            PasswordResetRepository.mark_used(record["id"])
            raise BadRequestError("OTP has expired. Please request a new one")
        if not secrets.compare_digest(hash_token(payload.otp), record["otp_hash"]):
            raise BadRequestError("Invalid OTP")

        reset_token = secrets.token_urlsafe(32)
        PasswordResetRepository.save_reset_token(record["id"], hash_token(reset_token))
        return VerifyOtpResponse(
            message="OTP verified successfully",
            reset_token=reset_token,
        )

    @staticmethod
    def reset_password(payload: ResetPasswordRequest) -> dict[str, str]:
        record = PasswordResetRepository.get_latest_valid_token(payload.email, payload.role)
        if record is None:
            raise BadRequestError("Invalid or expired password reset request")
        if datetime.utcnow() > record["expires_at"]:
            PasswordResetRepository.mark_used(record["id"])
            raise BadRequestError("Password reset token has expired")

        verified = False
        if payload.reset_token and record.get("reset_token_hash"):
            verified = secrets.compare_digest(
                hash_token(payload.reset_token),
                record["reset_token_hash"],
            )
        elif payload.otp:
            verified = secrets.compare_digest(
                hash_token(payload.otp),
                record["otp_hash"],
            )

        if not verified:
            raise BadRequestError("Invalid OTP or reset token")

        password_hash, password_salt = hash_password(payload.new_password)
        if payload.role == "admin":
            updated = AdminRepository.update_password(
                payload.email, password_hash, password_salt
            )
        else:
            updated = LabourRepository.update_password(
                payload.email, password_hash, password_salt, payload.new_password
            )

        if updated == 0:
            raise BadRequestError("Account not found")

        PasswordResetRepository.mark_used(record["id"])
        return {"message": "Password has been reset successfully"}

    @staticmethod
    def change_password(
        current_user: AuthenticatedUser,
        payload: ChangePasswordRequest,
    ) -> dict[str, str]:
        record = (
            AdminRepository.get_by_id(current_user.id)
            if current_user.role == "admin"
            else LabourRepository.get_by_id(current_user.id)
        )
        if record is None:
            raise UnauthorizedError("User account not found")
        if not verify_password(
            payload.current_password, record["password_hash"], record["password_salt"]
        ):
            raise BadRequestError("Current password is incorrect")

        password_hash, password_salt = hash_password(payload.new_password)
        if current_user.role == "admin":
            AdminRepository.update_password(
                record["email"], password_hash, password_salt
            )
        else:
            LabourRepository.update_password(
                record["email"], password_hash, password_salt, payload.new_password
            )

        return {"message": "Password changed successfully"}
