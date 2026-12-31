"""Repositories for admins, labours, and password reset tokens."""

from datetime import datetime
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
        password_salt: str,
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
    def update_password(email: str, password_hash: str, password_salt: str) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE admins SET password_hash = %s, password_salt = %s WHERE email = %s",
                (password_hash, password_salt, email),
            )
            return cursor.rowcount


class LabourRepository:
    """SQL operations for the `labours` table."""

    @staticmethod
    def create(
        name: str,
        email: str,
        phone: str,
        password_hash: str,
        password_salt: str,
        password_plain: str,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO labours (name, email, phone, password_hash, password_salt, password_plain)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (name, email, phone, password_hash, password_salt, password_plain),
            )

    @staticmethod
    def get_by_email(email: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt, "
                "profile_picture, assigned_work FROM labours WHERE email = %s",
                (email,),
            )
            return cursor.fetchone()

    @staticmethod
    def get_by_phone(phone: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt, "
                "profile_picture, assigned_work FROM labours WHERE phone = %s",
                (phone,),
            )
            return cursor.fetchone()

    @staticmethod
    def get_by_id(labour_id: int) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_hash, password_salt, "
                "profile_picture, assigned_work FROM labours WHERE id = %s",
                (labour_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def list_all() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email, phone, password_plain FROM labours ORDER BY id DESC"
            )
            return cursor.fetchall()

    @staticmethod
    def update_by_admin(
        labour_id: int,
        name: str,
        phone: str,
        password_hash: str,
        password_salt: str,
        password_plain: str,
    ) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET name = %s, phone = %s, password_hash = %s, "
                "password_salt = %s, password_plain = %s WHERE id = %s",
                (name, phone, password_hash, password_salt, password_plain, labour_id),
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
        password_salt: str,
        password_plain: str,
    ) -> int:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE labours SET password_hash = %s, password_salt = %s, password_plain = %s "
                "WHERE email = %s",
                (password_hash, password_salt, password_plain, email),
            )
            return cursor.rowcount

    @staticmethod
    def delete(labour_id: int) -> int:
        with get_cursor() as cursor:
            cursor.execute("DELETE FROM labours WHERE id = %s", (labour_id,))
            return cursor.rowcount


class PasswordResetRepository:
    """SQL operations for the `password_reset_tokens` table."""

    @staticmethod
    def invalidate_active_tokens(email: str, role: str) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "UPDATE password_reset_tokens SET used = 1 "
                "WHERE email = %s AND role = %s AND used = 0",
                (email, role),
            )

    @staticmethod
    def create_token(
        email: str,
        role: str,
        otp_hash: str,
        expires_at: datetime,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO password_reset_tokens (email, role, otp_hash, expires_at, used)
                VALUES (%s, %s, %s, %s, 0)
                """,
                (email, role, otp_hash, expires_at.strftime("%Y-%m-%d %H:%M:%S")),
            )

    @staticmethod
    def get_latest_valid_token(email: str, role: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                SELECT id, email, role, otp_hash, reset_token_hash, expires_at, used
                FROM password_reset_tokens
                WHERE email = %s AND role = %s AND used = 0
                ORDER BY id DESC
                LIMIT 1
                """,
                (email, role),
            )
            return cursor.fetchone()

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


IntegrityError = pymysql.IntegrityError
