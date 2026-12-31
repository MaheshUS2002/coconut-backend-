"""Repositories for work assignments, attendance, salaries, and advances."""

from typing import Any

from app.core.database import get_cursor


class WorkAssignmentRepository:
    """SQL operations for `work_assignments`."""

    @staticmethod
    def create(labour_email: str, work_type: str, work_date: str, location: str) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO work_assignments (labour_email, work_type, work_date, location) "
                "VALUES (%s, %s, %s, %s)",
                (labour_email, work_type, work_date, location),
            )

    @staticmethod
    def list_by_email(labour_email: str) -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT work_type, work_date, location, created_at "
                "FROM work_assignments WHERE labour_email = %s "
                "ORDER BY work_date DESC, id DESC",
                (labour_email,),
            )
            return cursor.fetchall()


class AttendanceRepository:
    """SQL operations for `labour_attendance`."""

    @staticmethod
    def upsert(labour_email: str, attendance_date: str, work_type: str, status: str) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO labour_attendance "
                "(labour_email, attendance_date, work_type, status) "
                "VALUES (%s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE work_type = VALUES(work_type), status = VALUES(status)",
                (labour_email, attendance_date, work_type, status),
            )

    @staticmethod
    def list_by_email(labour_email: str) -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT attendance_date, work_type, status FROM labour_attendance "
                "WHERE labour_email = %s ORDER BY attendance_date DESC",
                (labour_email,),
            )
            return cursor.fetchall()

    @staticmethod
    def list_all_with_labour() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT a.attendance_date, a.work_type, a.status, "
                "l.id AS labour_id, l.name AS labour_name, l.email AS labour_email, "
                "l.profile_picture AS labour_profile_picture "
                "FROM labour_attendance a "
                "LEFT JOIN labours l ON l.email = a.labour_email "
                "ORDER BY a.attendance_date DESC, l.name ASC"
            )
            return cursor.fetchall()


class SalaryRepository:
    """SQL operations for `labour_salaries`."""

    @staticmethod
    def create(
        labour_email: str,
        amount: float,
        payment_date: str,
        status: str,
        transaction_type: str,
        note: str,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO labour_salaries "
                "(labour_email, amount, payment_date, status, transaction_type, note) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (labour_email, amount, payment_date, status, transaction_type, note),
            )

    @staticmethod
    def list_by_email(labour_email: str) -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT amount, payment_date, status, transaction_type, note "
                "FROM labour_salaries WHERE labour_email = %s "
                "ORDER BY payment_date DESC, id DESC",
                (labour_email,),
            )
            return cursor.fetchall()

    @staticmethod
    def list_all_with_labour() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT s.id, s.amount, s.payment_date, s.status, s.transaction_type, s.note, "
                "l.name AS labour_name, l.email AS labour_email, "
                "l.profile_picture AS labour_profile_picture "
                "FROM labour_salaries s "
                "LEFT JOIN labours l ON l.email = s.labour_email "
                "ORDER BY s.payment_date DESC, s.id DESC"
            )
            return cursor.fetchall()


class AdvanceRepository:
    """SQL operations for `labour_advances`."""

    @staticmethod
    def create(
        labour_email: str,
        amount: float,
        advance_date: str,
        advance_time: str,
        note: str,
    ) -> None:
        with get_cursor() as cursor:
            cursor.execute(
                "INSERT INTO labour_advances "
                "(labour_email, amount, advance_date, advance_time, note) "
                "VALUES (%s, %s, %s, %s, %s)",
                (labour_email, amount, advance_date, advance_time, note),
            )

    @staticmethod
    def list_by_email(labour_email: str) -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT amount, advance_date, advance_time, note "
                "FROM labour_advances WHERE labour_email = %s "
                "ORDER BY advance_date DESC, advance_time DESC, id DESC",
                (labour_email,),
            )
            return cursor.fetchall()

    @staticmethod
    def list_all_with_labour() -> list[dict[str, Any]]:
        with get_cursor() as cursor:
            cursor.execute(
                "SELECT a.id, a.amount, a.advance_date, a.advance_time, a.note, "
                "l.name AS labour_name, l.email AS labour_email "
                "FROM labour_advances a "
                "LEFT JOIN labours l ON l.email = a.labour_email "
                "ORDER BY a.advance_date DESC, a.advance_time DESC, a.id DESC"
            )
            return cursor.fetchall()
