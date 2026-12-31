"""Security utilities: password hashing, JWT tokens, and role-based access control."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any, Callable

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


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hash a password with PBKDF2-HMAC-SHA256 using 200,000 iterations."""
    password_salt = salt or secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        password_salt.encode("utf-8"),
        200_000,
    ).hex()
    return password_hash, password_salt


def verify_password(plain_password: str, expected_hash: str, salt: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash and salt."""
    computed_hash, _ = hash_password(plain_password, salt)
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
    """Create a signed JWT access token."""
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
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Malformed authentication token") from exc

    return AuthenticatedUser(
        id=user_id,
        email=email,
        name=name,
        role=role,
        phone=phone,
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


require_admin = require_roles("admin")
require_labour = require_roles("labour")
require_any_user = require_roles("admin", "labour")
