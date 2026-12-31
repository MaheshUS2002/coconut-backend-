"""Admin routes for managing labours, work, attendance, salaries, advances, and reports."""

from typing import Any
from fastapi import APIRouter, Depends

from app.core.security import require_admin
from app.schemas.auth import LabourRegisterRequest
from app.schemas.common import MessageResponse
from app.schemas.labour import (
    LabourAdminUpdateRequest,
    LabourAdvanceRequest,
    LabourMailRequest,
    LabourSalaryRequest,
    WorkAssignmentRequest,
)
from app.schemas.report import AdminReportResponse
from app.services.email_service import EmailService
from app.services.labour_service import LabourService
from app.services.report_service import ReportService

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin - Labour & Operations"],
    dependencies=[Depends(require_admin)],
)


@router.post("/labours", response_model=MessageResponse)
def create_labour_by_admin(labour: LabourRegisterRequest) -> dict[str, str]:
    return LabourService.create_labour(labour)


@router.get("/labours")
def list_labours() -> list[dict[str, Any]]:
    return LabourService.list_labours()


@router.put("/labours/{labour_id}", response_model=MessageResponse)
def update_labour_by_admin(
    labour_id: int,
    labour: LabourAdminUpdateRequest,
) -> dict[str, str]:
    return LabourService.update_labour(labour_id, labour)


@router.delete("/labours/{labour_id}", response_model=MessageResponse)
def delete_labour_by_admin(labour_id: int) -> dict[str, str]:
    return LabourService.delete_labour(labour_id)


@router.post("/labours/send-mail")
def send_labour_mail(payload: LabourMailRequest) -> dict[str, str]:
    return EmailService.send_labour_work_reminder(payload.email)


@router.post("/work", response_model=MessageResponse)
def assign_labour_work(assignment: WorkAssignmentRequest) -> dict[str, str]:
    return LabourService.assign_work(assignment)


@router.post("/salary", response_model=MessageResponse)
def add_labour_salary(salary: LabourSalaryRequest) -> dict[str, str]:
    return LabourService.add_salary(salary)


@router.get("/attendance")
def list_labour_attendance() -> list[dict[str, Any]]:
    return LabourService.list_all_attendance()


@router.get("/payments")
def list_labour_payments() -> list[dict[str, Any]]:
    return LabourService.list_all_payments()


@router.get("/reports", response_model=AdminReportResponse)
def admin_reports() -> AdminReportResponse:
    return ReportService.get_admin_reports()


@router.post("/advances", response_model=MessageResponse)
def add_labour_advance(advance: LabourAdvanceRequest) -> dict[str, str]:
    return LabourService.add_advance(advance)


@router.get("/advances")
def list_labour_advances() -> list[dict[str, Any]]:
    return LabourService.list_all_advances()
