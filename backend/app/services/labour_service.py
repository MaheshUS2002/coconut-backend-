"""Labour management, work assignment, attendance, salary, and advance business logic."""

from typing import Any

from app.core.exceptions import ConflictError, ExternalServiceError, NotFoundError
from app.core.security import hash_password
from app.repositories.labour_ops_repository import (
    AdvanceRepository,
    AttendanceRepository,
    SalaryRepository,
    WorkAssignmentRepository,
)
from app.repositories.user_repository import IntegrityError, LabourRepository
from app.schemas.auth import LabourRegisterRequest
from app.schemas.labour import (
    LabourAdminUpdateRequest,
    LabourAdvanceRequest,
    LabourAttendanceRequest,
    LabourProfileUpdateRequest,
    LabourSalaryRequest,
    WorkAssignmentRequest,
)


class LabourService:
    """Business logic for labour accounts and operations."""

    @staticmethod
    def create_labour(payload: LabourRegisterRequest) -> dict[str, str]:
        password_hash, password_salt = hash_password(payload.password)
        try:
            LabourRepository.create(
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                password_hash=password_hash,
                password_salt=password_salt,
                is_verified=1,
                is_active=1,
            )
        except IntegrityError as exc:
            raise ConflictError("A user with this email already exists") from exc
        return {"message": "Labour account created successfully"}

    @staticmethod
    def list_labours() -> list[dict[str, Any]]:
        records = LabourRepository.list_all()
        return [
            {
                "id": record["id"],
                "name": record["name"],
                "email": record["email"],
                "phone": record["phone"],
                "is_verified": bool(record.get("is_verified", 1)),
                "is_active": bool(record.get("is_active", 1)),
            }
            for record in records
        ]

    @staticmethod
    def update_labour(labour_id: int, payload: LabourAdminUpdateRequest) -> dict[str, str]:
        password_hash, password_salt = hash_password(payload.password)
        updated = LabourRepository.update_by_admin(
            labour_id=labour_id,
            name=payload.name,
            phone=payload.phone,
            password_hash=password_hash,
            password_salt=password_salt,
        )
        if updated == 0:
            raise NotFoundError("Labour not found")
        return {"message": "Labour updated successfully"}

    @staticmethod
    def delete_labour(labour_id: int) -> dict[str, str]:
        deleted = LabourRepository.delete(labour_id)
        if deleted == 0:
            raise NotFoundError("Labour not found")
        return {"message": "Labour deleted successfully"}

    @staticmethod
    def get_profile(email: str) -> dict[str, Any]:
        record = LabourRepository.get_by_email(email.strip().lower())
        if record is None:
            raise NotFoundError("Labour not found")
        return {
            "id": record["id"],
            "name": record["name"],
            "email": record["email"],
            "phone": record["phone"],
            "profile_picture": record["profile_picture"],
            "assigned_work": record["assigned_work"],
        }

    @staticmethod
    def update_profile(payload: LabourProfileUpdateRequest) -> dict[str, str]:
        LabourRepository.update_profile(
            email=payload.email,
            profile_picture=payload.profile_picture,
            assigned_work=payload.assigned_work,
        )
        return {"message": "Profile updated"}

    @staticmethod
    def assign_work(payload: WorkAssignmentRequest) -> dict[str, str]:
        WorkAssignmentRepository.create(
            labour_email=payload.email,
            work_type=payload.work_type,
            work_date=payload.work_date,
            location=payload.location.strip(),
        )
        LabourRepository.update_assigned_work(payload.email, payload.work_type)
        return {"message": "Work assigned"}

    @staticmethod
    def get_labour_work(email: str) -> list[dict[str, Any]]:
        return WorkAssignmentRepository.list_by_email(email.strip().lower())

    @staticmethod
    def save_attendance(payload: LabourAttendanceRequest) -> dict[str, str]:
        try:
            AttendanceRepository.upsert(
                labour_email=payload.email,
                attendance_date=payload.attendance_date,
                work_type=payload.work_type,
                status=payload.status,
            )
        except Exception as exc:
            raise ExternalServiceError(f"Unable to save attendance: {exc}") from exc
        return {"message": "Attendance saved"}

    @staticmethod
    def get_labour_attendance(email: str) -> list[dict[str, Any]]:
        return AttendanceRepository.list_by_email(email.strip().lower())

    @staticmethod
    def list_all_attendance() -> list[dict[str, Any]]:
        return AttendanceRepository.list_all_with_labour()

    @staticmethod
    def add_salary(payload: LabourSalaryRequest) -> dict[str, str]:
        SalaryRepository.create(
            labour_email=payload.email,
            amount=payload.amount,
            payment_date=payload.payment_date,
            status=payload.status,
            transaction_type=payload.transaction_type,
            note=payload.note.strip(),
        )
        return {"message": "Salary added"}

    @staticmethod
    def get_labour_salary(email: str) -> list[dict[str, Any]]:
        return SalaryRepository.list_by_email(email.strip().lower())

    @staticmethod
    def list_all_payments() -> list[dict[str, Any]]:
        records = SalaryRepository.list_all_with_labour()
        return [{**record, "amount": float(record["amount"])} for record in records]

    @staticmethod
    def add_advance(payload: LabourAdvanceRequest) -> dict[str, str]:
        AdvanceRepository.create(
            labour_email=payload.email,
            amount=payload.amount,
            advance_date=payload.advance_date,
            advance_time=payload.advance_time,
            note=payload.note.strip(),
        )
        return {"message": "Labour advance added successfully"}

    @staticmethod
    def list_all_advances() -> list[dict[str, Any]]:
        records = AdvanceRepository.list_all_with_labour()
        return [{**record, "amount": float(record["amount"])} for record in records]

    @staticmethod
    def get_labour_advances(email: str) -> list[dict[str, Any]]:
        records = AdvanceRepository.list_by_email(email.strip().lower())
        return [{**record, "amount": float(record["amount"])} for record in records]
