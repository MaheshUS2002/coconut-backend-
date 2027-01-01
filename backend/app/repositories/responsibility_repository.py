"""Repository for user screen permissions."""

from typing import Any

from app.core.database import get_cursor


class ResponsibilityRepository:
    """SQL operations for `user_screen_permissions`."""

    @staticmethod
    def get_by_email(labour_email: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, labour_email, allowed_screens, updated_by, updated_at "
                "FROM user_screen_permissions WHERE labour_email = %s",
                (labour_email,),
            )
            return cursor.fetchone()

    @staticmethod
    def list_all_with_labours() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT l.id, l.name, l.email, l.phone, l.is_active, l.is_verified, "
                "p.allowed_screens, p.updated_by "
                "FROM labours l "
                "LEFT JOIN user_screen_permissions p ON p.labour_email = l.email "
                "ORDER BY l.id DESC"
            )
            return cursor.fetchall()

    @staticmethod
    def upsert(labour_email: str, allowed_screens_json: str, updated_by: str) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO user_screen_permissions (labour_email, allowed_screens, updated_by)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    allowed_screens = VALUES(allowed_screens),
                    updated_by = VALUES(updated_by)
                """,
                (labour_email, allowed_screens_json, updated_by),
            )
