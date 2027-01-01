"""Security utilities: bcrypt password hashing, JWT tokens, RBAC, and logout revocation."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any, Callable

import bcrypt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

from app.core.config import settings
from app.core.exceptions import ForbiddenError, UnauthorizedError


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Authenticated user context extracted from a verified JWT."""

    id: int
    email: str
    name: str
    role: str
    phone: str | None = None
    jti: str | None = None


def hash_password(password: str, _salt: str | None = None) -> tuple[str, str]:
    """Hash a password with bcrypt. Returns (bcrypt_hash, '')."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")
    return hashed, ""


def verify_password(plain_password: str, expected_hash: str, salt: str = "") -> bool:
    """Verify a plaintext password against bcrypt (or legacy PBKDF2 hash)."""
    if expected_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"),
                expected_hash.encode("utf-8"),
            )
        except ValueError:
            return False
    # Legacy PBKDF2 fallback for migration compatibility
    computed_hash = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        200_000,
    ).hex()
    return secrets.compare_digest(computed_hash, expected_hash)


def hash_token(value: str) -> str:
    """Return a SHA-256 hex digest for OTPs and reset tokens."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generate_otp(length: int = 6) -> str:
    """Generate a cryptographically secure numeric OTP."""
    upper_bound = 10**length
    return str(secrets.randbelow(upper_bound)).zfill(length)


def create_access_token(
    subject: str | int,
    role: str,
    email: str,
    name: str,
    phone: str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token with unique jti."""
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "email": email,
        "name": name,
        "phone": phone,
        "jti": secrets.token_hex(16),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Access token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token") from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """FastAPI dependency that extracts and validates the current user from Bearer token."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Authentication credentials were not provided")

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
        email = str(payload["email"])
        name = str(payload["name"])
        role = str(payload["role"])
        phone = payload.get("phone")
        jti = payload.get("jti")
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Malformed authentication token") from exc

    from app.repositories.user_repository import LabourRepository, RevokedTokenRepository

    if jti and RevokedTokenRepository.is_revoked(str(jti)):
        raise UnauthorizedError("Session has been logged out. Please sign in again.")

    if role in ("labour", "user"):
        record = LabourRepository.get_by_id(user_id)
        if record is not None and not bool(record.get("is_active", 1)):
            raise ForbiddenError("Your account has been deactivated by the administrator.")

    return AuthenticatedUser(
        id=user_id,
        email=email,
        name=name,
        role=role,
        phone=phone,
        jti=str(jti) if jti else None,
    )


def require_roles(*allowed_roles: str) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Dependency factory enforcing that the authenticated user holds an allowed role."""

    def _role_checker(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed_roles:
            raise ForbiddenError(
                f"Access denied. Required role: {', '.join(allowed_roles)}"
            )
        return current_user

    return _role_checker


def require_screen(screen_key: str) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Dependency factory enforcing that a user has permission for a given screen."""

    def _screen_checker(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role == "admin":
            return current_user
        from app.services.responsibility_service import ResponsibilityService

        allowed = ResponsibilityService.get_allowed_screens_for_user(
            current_user.role, current_user.email
        )
        if screen_key not in allowed:
            raise ForbiddenError(
                f"Access denied. Screen '{screen_key}' is disabled for your account."
            )
        return current_user

    return _screen_checker


require_admin = require_roles("admin")
require_labour = require_roles("labour", "user")
require_any_user = require_roles("admin", "labour", "user")
