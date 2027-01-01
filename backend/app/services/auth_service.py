"""Authentication, OTP registration, rate-limited login, logout, and password recovery."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import secrets
import time

from app.core.config import settings
from app.core.exceptions import (
    AppException,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
)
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
    RevokedTokenRepository,
)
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
    VerifyOtpRequest,
    VerifyOtpResponse,
    VerifyRegistrationOtpRequest,
)
from app.services.email_service import EmailService
from app.services.responsibility_service import ResponsibilityService

# In-memory sliding window rate limiter for login attempts
_LOGIN_ATTEMPTS: dict[str, list[float]] = defaultdict(list)


def clear_login_rate_limits() -> None:
    """Clear login rate-limit state (used in automated tests)."""
    _LOGIN_ATTEMPTS.clear()


class AuthService:
    """Handles registration with OTP, rate-limited login, logout, and password recovery."""

    @staticmethod
    def _normalize_role(role: str) -> str:
        return "admin" if role == "admin" else "user"

    @staticmethod
    def _check_rate_limit(key: str) -> None:
        now = time.time()
        window = settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
        attempts = [ts for ts in _LOGIN_ATTEMPTS[key] if now - ts < window]
        _LOGIN_ATTEMPTS[key] = attempts
        if len(attempts) >= settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS:
            raise AppException(
                detail="Too many failed login attempts. Please wait a few minutes and try again.",
                status_code=429,
            )

    @staticmethod
    def _record_failed_attempt(key: str) -> None:
        _LOGIN_ATTEMPTS[key].append(time.time())

    @staticmethod
    def _clear_attempts(key: str) -> None:
        _LOGIN_ATTEMPTS.pop(key, None)

    @staticmethod
    def _parse_dt(value: datetime | str) -> datetime:
        if isinstance(value, str):
            return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return value

    @classmethod
    def _is_expired(cls, expires_at: datetime | str) -> bool:
        return datetime.utcnow() > cls._parse_dt(expires_at)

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
        # Nobody can register using the admin email
        if settings.ADMIN_EMAIL and payload.email == settings.ADMIN_EMAIL:
            raise ForbiddenError("Cannot register with the administrator email address")
        if AdminRepository.get_by_email(payload.email) is not None:
            raise ForbiddenError("Cannot register with the administrator email address")

        existing = LabourRepository.get_by_email(payload.email)
        if existing is not None:
            raise ConflictError("An account with this email already exists")

        password_hash, password_salt = hash_password(payload.password)
        try:
            LabourRepository.create(
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                password_hash=password_hash,
                password_salt=password_salt,
                is_verified=0,
                is_active=1,
            )
        except IntegrityError as exc:
            raise ConflictError("An account with this email already exists") from exc

        otp = generate_otp(6)
        expires_at = datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
        PasswordResetRepository.invalidate_active_tokens(payload.email, "user", "register")
        PasswordResetRepository.create_token(
            email=payload.email,
            role="user",
            otp_hash=hash_token(otp),
            expires_at=expires_at,
            purpose="register",
        )
        EmailService.send_registration_otp(
            recipient=payload.email,
            otp=otp,
            expire_minutes=settings.OTP_EXPIRE_MINUTES,
        )
        return {
            "message": "Registration successful. Please verify the 6-digit OTP sent to your email."
        }

    @classmethod
    def verify_registration_otp(cls, payload: VerifyRegistrationOtpRequest) -> dict[str, str]:
        record = PasswordResetRepository.get_latest_valid_token(
            payload.email, "user", "register"
        )
        if record is None:
            raise BadRequestError("Invalid or expired OTP")
        if cls._is_expired(record["expires_at"]):
            PasswordResetRepository.mark_used(record["id"])
            raise BadRequestError("OTP has expired. Please request a new one.")

        if not secrets.compare_digest(hash_token(payload.otp), record["otp_hash"]):
            attempts = PasswordResetRepository.increment_attempts(record["id"])
            if attempts >= settings.OTP_MAX_ATTEMPTS:
                PasswordResetRepository.mark_used(record["id"])
                raise BadRequestError(
                    "Maximum OTP attempts exceeded. Please request a new OTP."
                )
            remaining = settings.OTP_MAX_ATTEMPTS - attempts
            raise BadRequestError(f"Invalid OTP. {remaining} attempt(s) remaining.")

        LabourRepository.mark_verified(payload.email)
        PasswordResetRepository.mark_used(record["id"])
        return {"message": "Email verified successfully. Your account is now active."}

    @classmethod
    def resend_otp(cls, payload: ResendOtpRequest) -> dict[str, str]:
        normalized_role = "admin" if payload.role == "admin" else "user"
        existing = PasswordResetRepository.get_latest_valid_token(
            payload.email, normalized_role, payload.purpose
        )
        if existing and existing.get("created_at"):
            created_at = cls._parse_dt(existing["created_at"])
            elapsed = (datetime.utcnow() - created_at).total_seconds()
            if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
                wait_seconds = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
                raise AppException(
                    detail=f"Please wait {wait_seconds} seconds before resending OTP.",
                    status_code=429,
                )

        if payload.purpose == "register":
            user = LabourRepository.get_by_email(payload.email)
            if user is None:
                return {"message": "If the account exists, a new OTP has been sent."}
            if bool(user.get("is_verified", 0)):
                raise BadRequestError("Account is already verified.")
        else:
            user = (
                AdminRepository.get_by_email(payload.email)
                if normalized_role == "admin"
                else LabourRepository.get_by_email(payload.email)
            )
            if user is None:
                return {"message": "If an account with that email exists, an OTP has been sent."}

        otp = generate_otp(6)
        expires_at = datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
        PasswordResetRepository.invalidate_active_tokens(
            payload.email, normalized_role, payload.purpose
        )
        PasswordResetRepository.create_token(
            email=payload.email,
            role=normalized_role,
            otp_hash=hash_token(otp),
            expires_at=expires_at,
            purpose=payload.purpose,
        )
        if payload.purpose == "register":
            EmailService.send_registration_otp(
                recipient=payload.email,
                otp=otp,
                expire_minutes=settings.OTP_EXPIRE_MINUTES,
            )
        else:
            EmailService.send_password_reset_otp(
                recipient=payload.email,
                otp=otp,
                role=normalized_role,
                expire_minutes=settings.OTP_EXPIRE_MINUTES,
            )
        return {"message": "A new 6-digit OTP has been sent to your email."}

    @staticmethod
    def _build_token_response(record: dict, role: str) -> TokenResponse:
        public_role = "admin" if role == "admin" else "user"
        token = create_access_token(
            subject=record["id"],
            role=public_role,
            email=record["email"],
            name=record["name"],
            phone=record.get("phone"),
        )
        allowed_screens = ResponsibilityService.get_allowed_screens_for_user(
            public_role, record["email"]
        )
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            role=public_role,  # type: ignore[arg-type]
            name=record["name"],
            email=record["email"],
            phone=record.get("phone"),
            allowed_screens=allowed_screens,
        )

    @classmethod
    def _validate_user_account_status(cls, record: dict) -> None:
        if not bool(record.get("is_verified", 1)):
            raise ForbiddenError("Please verify your email OTP before signing in.")
        if not bool(record.get("is_active", 1)):
            raise ForbiddenError("Your account has been deactivated by the administrator.")

    @classmethod
    def login_admin(cls, payload: AdminLoginRequest, client_ip: str = "local") -> TokenResponse:
        rate_key = f"{client_ip}:{payload.email}"
        cls._check_rate_limit(rate_key)
        record = AdminRepository.get_by_email(payload.email)
        if record is None or not verify_password(
            payload.password, record["password_hash"], record.get("password_salt", "")
        ):
            cls._record_failed_attempt(rate_key)
            raise UnauthorizedError("Invalid email or password")
        cls._clear_attempts(rate_key)
        return cls._build_token_response(record, "admin")

    @classmethod
    def login_labour(cls, payload: LabourLoginRequest, client_ip: str = "local") -> TokenResponse:
        rate_key = f"{client_ip}:{payload.phone}"
        cls._check_rate_limit(rate_key)
        record = LabourRepository.get_by_phone(payload.phone)
        if record is None or not verify_password(
            payload.password, record["password_hash"], record.get("password_salt", "")
        ):
            cls._record_failed_attempt(rate_key)
            raise UnauthorizedError("Invalid phone number or password")
        cls._validate_user_account_status(record)
        cls._clear_attempts(rate_key)
        return cls._build_token_response(record, "user")

    @classmethod
    def login_unified(
        cls,
        payload: UnifiedLoginRequest,
        client_ip: str = "local",
    ) -> TokenResponse:
        identifier = payload.identifier.strip()
        is_email = "@" in identifier
        normalized_email = identifier.lower()
        normalized_phone = identifier.replace(" ", "").replace("-", "")
        rate_key = f"{client_ip}:{normalized_email if is_email else normalized_phone}"
        cls._check_rate_limit(rate_key)

        if payload.role == "admin":
            record = AdminRepository.get_by_email(normalized_email)
            if record is None or not verify_password(
                payload.password, record["password_hash"], record.get("password_salt", "")
            ):
                cls._record_failed_attempt(rate_key)
                raise UnauthorizedError("Invalid admin credentials")
            cls._clear_attempts(rate_key)
            return cls._build_token_response(record, "admin")

        if payload.role in ("labour", "user"):
            record = (
                LabourRepository.get_by_email(normalized_email)
                if is_email
                else LabourRepository.get_by_phone(normalized_phone)
            )
            if record is None or not verify_password(
                payload.password, record["password_hash"], record.get("password_salt", "")
            ):
                cls._record_failed_attempt(rate_key)
                raise UnauthorizedError("Invalid credentials")
            cls._validate_user_account_status(record)
            cls._clear_attempts(rate_key)
            return cls._build_token_response(record, "user")

        # Auto-detect role when omitted
        if is_email:
            admin_record = AdminRepository.get_by_email(normalized_email)
            if admin_record is not None and verify_password(
                payload.password,
                admin_record["password_hash"],
                admin_record.get("password_salt", ""),
            ):
                cls._clear_attempts(rate_key)
                return cls._build_token_response(admin_record, "admin")

            labour_record = LabourRepository.get_by_email(normalized_email)
            if labour_record is not None and verify_password(
                payload.password,
                labour_record["password_hash"],
                labour_record.get("password_salt", ""),
            ):
                cls._validate_user_account_status(labour_record)
                cls._clear_attempts(rate_key)
                return cls._build_token_response(labour_record, "user")
        else:
            labour_record = LabourRepository.get_by_phone(normalized_phone)
            if labour_record is not None and verify_password(
                payload.password,
                labour_record["password_hash"],
                labour_record.get("password_salt", ""),
            ):
                cls._validate_user_account_status(labour_record)
                cls._clear_attempts(rate_key)
                return cls._build_token_response(labour_record, "user")

        cls._record_failed_attempt(rate_key)
        raise UnauthorizedError("Invalid credentials")

    @staticmethod
    def logout(current_user: AuthenticatedUser) -> dict[str, str]:
        if current_user.jti:
            expires_at = datetime.now(timezone.utc) + timedelta(
                minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
            )
            RevokedTokenRepository.revoke(current_user.jti, expires_at)
        return {"message": "Logged out successfully"}

    @staticmethod
    def forgot_password(payload: ForgotPasswordRequest) -> dict[str, str]:
        normalized_role = "admin" if payload.role == "admin" else "user"
        user = (
            AdminRepository.get_by_email(payload.email)
            if normalized_role == "admin"
            else LabourRepository.get_by_email(payload.email)
        )
        generic_message = (
            "If an account with that email exists, a password reset OTP has been sent."
        )
        if user is None:
            return {"message": generic_message}

        otp = generate_otp(6)
        expires_at = datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
        PasswordResetRepository.invalidate_active_tokens(
            payload.email, normalized_role, "reset"
        )
        PasswordResetRepository.create_token(
            email=payload.email,
            role=normalized_role,
            otp_hash=hash_token(otp),
            expires_at=expires_at,
            purpose="reset",
        )
        EmailService.send_password_reset_otp(
            recipient=payload.email,
            otp=otp,
            role=normalized_role,
            expire_minutes=settings.OTP_EXPIRE_MINUTES,
        )
        return {"message": generic_message}

    @classmethod
    def verify_reset_otp(cls, payload: VerifyOtpRequest) -> VerifyOtpResponse:
        normalized_role = "admin" if payload.role == "admin" else "user"
        record = PasswordResetRepository.get_latest_valid_token(
            payload.email, normalized_role, "reset"
        )
        if record is None:
            raise BadRequestError("Invalid or expired OTP")
        if cls._is_expired(record["expires_at"]):
            PasswordResetRepository.mark_used(record["id"])
            raise BadRequestError("OTP has expired. Please request a new one")
        if not secrets.compare_digest(hash_token(payload.otp), record["otp_hash"]):
            attempts = PasswordResetRepository.increment_attempts(record["id"])
            if attempts >= settings.OTP_MAX_ATTEMPTS:
                PasswordResetRepository.mark_used(record["id"])
                raise BadRequestError(
                    "Maximum OTP attempts exceeded. Please request a new OTP."
                )
            remaining = settings.OTP_MAX_ATTEMPTS - attempts
            raise BadRequestError(f"Invalid OTP. {remaining} attempt(s) remaining.")

        reset_token = secrets.token_urlsafe(32)
        PasswordResetRepository.save_reset_token(record["id"], hash_token(reset_token))
        return VerifyOtpResponse(
            message="OTP verified successfully",
            reset_token=reset_token,
        )

    @classmethod
    def reset_password(cls, payload: ResetPasswordRequest) -> dict[str, str]:
        normalized_role = "admin" if payload.role == "admin" else "user"
        record = PasswordResetRepository.get_latest_valid_token(
            payload.email, normalized_role, "reset"
        )
        if record is None:
            raise BadRequestError("Invalid or expired password reset request")
        if cls._is_expired(record["expires_at"]):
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
        if normalized_role == "admin":
            updated = AdminRepository.update_password(
                payload.email, password_hash, password_salt
            )
        else:
            updated = LabourRepository.update_password(
                payload.email, password_hash, password_salt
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
            payload.current_password,
            record["password_hash"],
            record.get("password_salt", ""),
        ):
            raise BadRequestError("Current password is incorrect")

        password_hash, password_salt = hash_password(payload.new_password)
        if current_user.role == "admin":
            AdminRepository.update_password(
                record["email"], password_hash, password_salt
            )
        else:
            LabourRepository.update_password(
                record["email"], password_hash, password_salt
            )

        return {"message": "Password changed successfully"}
