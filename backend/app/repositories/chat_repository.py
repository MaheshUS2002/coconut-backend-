"""Repository for private per-user AI chat threads and messages."""

from typing import Any

from app.core.database import get_cursor


class ChatRepository:
    """SQL operations for `chat_threads` and `chat_messages`."""

    @staticmethod
    def create_thread(thread_id: str, user_id: int, user_role: str, title: str) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO chat_threads (thread_id, user_id, user_role, title)
                VALUES (%s, %s, %s, %s)
                """,
                (thread_id, user_id, user_role, title[:255]),
            )

    @staticmethod
    def get_thread(thread_id: str) -> dict[str, Any] | None:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, thread_id, user_id, user_role, title, created_at, updated_at "
                "FROM chat_threads WHERE thread_id = %s",
                (thread_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def list_threads_for_user(user_id: int, user_role: str) -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT thread_id, title, created_at, updated_at "
                "FROM chat_threads WHERE user_id = %s AND user_role = %s "
                "ORDER BY id DESC LIMIT 50",
                (user_id, user_role),
            )
            return cursor.fetchall()

    @staticmethod
    def add_message(thread_id: str, sender: str, content: str) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO chat_messages (thread_id, sender, content) VALUES (%s, %s, %s)",
                (thread_id, sender, content),
            )
            cursor.execute(
                "UPDATE chat_threads SET updated_at = CURRENT_TIMESTAMP WHERE thread_id = %s",
                (thread_id,),
            )

    @staticmethod
    def list_messages(thread_id: str) -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT id, sender, content, created_at "
                "FROM chat_messages WHERE thread_id = %s ORDER BY id ASC",
                (thread_id,),
            )
            return cursor.fetchall()
