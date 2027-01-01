"""Repositories for admins, users/labours, OTP tokens, and revoked JWTs."""

from datetime import datetime
import sqlite3
from typing import Any
import pymysql

from app.core.database import get_cursor


class AdminRepository:
    """SQL operations for the `admins` table."""

    @staticmethod
    def create(
        name: str,
        email: str,
        phone: str,
        password_hash: str,
        password_salt: str = "",
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO admins (name, email, phone, password_hash, password_salt)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (name, email, phone, password_hash, password_salt),
            )

    @staticmethod
    def get_by_email(email: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt "
                "FROM admins WHERE email = %s",
                (email,),
            )
            return cursor.fetchone()

    @staticmethod
    def get_by_id(admin_id: int) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt "
                "FROM admins WHERE id = %s",
                (admin_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def update_password(email: str, password_hash: str, password_salt: str = "") -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE admins SET password_hash = %s, password_salt = %s WHERE email = %s",
                (password_hash, password_salt, email),
            )
            return cursor.rowcount


class LabourRepository:
    """SQL operations for the `labours` (user) table."""

    @staticmethod
    def create(
        name: str,
        email: str,
        phone: str,
        password_hash: str,
        password_salt: str = "",
        is_verified: int = 0,
        is_active: int = 1,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO labours
                (name, email, phone, password_hash, password_salt, password_plain, is_verified, is_active)
                VALUES (%s, %s, %s, %s, %s, NULL, %s, %s)
                """,
                (name, email, phone, password_hash, password_salt, is_verified, is_active),
            )

    @staticmethod
    def get_by_email(email: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt, "
                "profile_picture, assigned_work, is_verified, is_active "
                "FROM labours WHERE email = %s",
                (email,),
            )
            return cursor.fetchone()

    @staticmethod
    def get_by_phone(phone: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt, "
                "profile_picture, assigned_work, is_verified, is_active "
                "FROM labours WHERE phone = %s",
                (phone,),
            )
            return cursor.fetchone()

    @staticmethod
    def get_by_id(labour_id: int) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt, "
                "profile_picture, assigned_work, is_verified, is_active "
                "FROM labours WHERE id = %s",
                (labour_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def list_all() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, is_verified, is_active "
                "FROM labours ORDER BY id DESC"
            )
            return cursor.fetchall()

    @staticmethod
    def mark_verified(email: str) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET is_verified = 1 WHERE email = %s",
                (email,),
            )
            return cursor.rowcount

    @staticmethod
    def set_active(labour_id: int, is_active: bool) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET is_active = %s WHERE id = %s",
                (1 if is_active else 0, labour_id),
            )
            return cursor.rowcount

    @staticmethod
    def update_by_admin(
        labour_id: int,
        name: str,
        phone: str,
        password_hash: str,
        password_salt: str = "",
    ) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET name = %s, phone = %s, password_hash = %s, "
                "password_salt = %s, password_plain = NULL WHERE id = %s",
                (name, phone, password_hash, password_salt, labour_id),
            )
            return cursor.rowcount

    @staticmethod
    def update_profile(email: str, profile_picture: str, assigned_work: str) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET profile_picture = %s, assigned_work = %s WHERE email = %s",
                (profile_picture, assigned_work, email),
            )
            return cursor.rowcount

    @staticmethod
    def update_assigned_work(email: str, work_type: str) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET assigned_work = %s WHERE email = %s",
                (work_type, email),
            )
            return cursor.rowcount

    @staticmethod
    def update_password(
        email: str,
        password_hash: str,
        password_salt: str = "",
    ) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET password_hash = %s, password_salt = %s, password_plain = NULL "
                "WHERE email = %s",
                (password_hash, password_salt, email),
            )
            return cursor.rowcount

    @staticmethod
    def delete(labour_id: int) -> int:
        with get_cursor() as cursor:
            cursor.execute("DELETE FROM labours WHERE id = %s", (labour_id,))
            return cursor.rowcount


class PasswordResetRepository:
    """SQL operations for `password_reset_tokens` (used for registration & reset OTPs)."""

    @staticmethod
    def invalidate_active_tokens(email: str, role: str, purpose: str = "reset") -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE password_reset_tokens SET used = 1 "
                "WHERE email = %s AND role = %s AND purpose = %s AND used = 0",
                (email, role, purpose),
            )

    @staticmethod
    def create_token(
        email: str,
        role: str,
        otp_hash: str,
        expires_at: datetime,
        purpose: str = "reset",
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO password_reset_tokens (email, role, purpose, otp_hash, attempts, expires_at, used)
                VALUES (%s, %s, %s, %s, 0, %s, 0)
                """,
                (email, role, purpose, otp_hash, expires_at.strftime("%Y-%m-%d %H:%M:%S")),
            )

    @staticmethod
    def get_latest_valid_token(
        email: str,
        role: str,
        purpose: str = "reset",
    ) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                SELECT id, email, role, purpose, otp_hash, reset_token_hash, attempts, expires_at, used, created_at
                FROM password_reset_tokens
                WHERE email = %s AND role = %s AND purpose = %s AND used = 0
                ORDER BY id DESC
                LIMIT 1
                """,
                (email, role, purpose),
            )
            return cursor.fetchone()

    @staticmethod
    def increment_attempts(token_id: int) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE password_reset_tokens SET attempts = attempts + 1 WHERE id = %s",
                (token_id,),
            )
            cursor.execute(
                "SELECT attempts FROM password_reset_tokens WHERE id = %s",
                (token_id,),
            )
            row = cursor.fetchone()
            return int(row["attempts"]) if row else 0

    @staticmethod
    def save_reset_token(token_id: int, reset_token_hash: str) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE password_reset_tokens SET reset_token_hash = %s WHERE id = %s",
                (reset_token_hash, token_id),
            )

    @staticmethod
    def mark_used(token_id: int) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE password_reset_tokens SET used = 1 WHERE id = %s",
                (token_id,),
            )


class RevokedTokenRepository:
    """SQL operations for `revoked_tokens` (server-side logout)."""

    @staticmethod
    def revoke(jti: str, expires_at: datetime) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO revoked_tokens (jti, expires_at) VALUES (%s, %s)",
                (jti, expires_at.strftime("%Y-%m-%d %H:%M:%S")),
            )

    @staticmethod
    def is_revoked(jti: str) -> bool:
        with get_cursor() as cursor:
            cursor.execute("SELECT jti FROM revoked_tokens WHERE jti = %s", (jti,))
            return cursor.fetchone() is not None


IntegrityError = (pymysql.IntegrityError, sqlite3.IntegrityError)
