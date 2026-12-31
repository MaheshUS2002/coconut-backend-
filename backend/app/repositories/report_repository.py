"""Repository for aggregated admin reports."""

from typing import Any

from app.core.database import get_cursor


class ReportRepository:
    """Aggregated SQL queries for admin dashboard reporting."""

    @staticmethod
    def get_admin_summary() -> dict[str, Any]:
        with get_cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS count FROM labours")
            total_labours = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) AS count FROM farms")
            total_farms = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) AS count FROM labour_attendance")
            attendance_records = cursor.fetchone()["count"]
            cursor.execute(
                "SELECT COUNT(*) AS count FROM labour_attendance WHERE status = 'Present'"
            )
            present_records = cursor.fetchone()["count"]
            cursor.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM labour_salaries")
            total_payments = cursor.fetchone()["total"]
            cursor.execute(
                "SELECT COUNT(*) AS count FROM labour_salaries "
                "WHERE status IN ('Paid', 'Paid Salary')"
            )
            paid_payments = cursor.fetchone()["count"]
            cursor.execute(
                "SELECT COUNT(*) AS count FROM labour_salaries "
                "WHERE status IN ('Pending', 'Expense')"
            )
            pending_payments = cursor.fetchone()["count"]

        return {
            "total_labours": total_labours,
            "total_farms": total_farms,
            "attendance_records": attendance_records,
            "present_records": present_records,
            "total_payments": float(total_payments),
            "paid_payments": paid_payments,
            "pending_payments": pending_payments,
        }
