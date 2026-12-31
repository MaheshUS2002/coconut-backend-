"""Labour portal routes (accessible by authenticated labours for their own data, or admins)."""

from typing import Any
from fastapi import APIRouter, Depends, Query

from app.core.exceptions import ForbiddenError
from app.core.security import AuthenticatedUser, require_any_user
from app.schemas.common import MessageResponse
from app.schemas.labour import LabourAttendanceRequest, LabourProfileUpdateRequest
from app.services.labour_service import LabourService

router = APIRouter(prefix="/api/labour", tags=["Labour Portal"])


def _resolve_target_email(
    requested_email: str | None,
    current_user: AuthenticatedUser,
) -> str:
    """Resolve and authorize the target labour email based on user role."""
    if current_user.role == "labour":
        if requested_email and requested_email.strip().lower() != current_user.email:
            raise ForbiddenError("Labours can only access their own records")
        return current_user.email
    if not requested_email or not requested_email.strip():
        return current_user.email
    return requested_email.strip().lower()


@router.get("/profile")
def labour_profile(
    email: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> dict[str, Any]:
    target_email = _resolve_target_email(email, current_user)
    return LabourService.get_profile(target_email)


@router.put("/profile", response_model=MessageResponse)
def update_labour_profile(
    profile: LabourProfileUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> dict[str, str]:
    _resolve_target_email(profile.email, current_user)
    return LabourService.update_profile(profile)


@router.get("/work")
def labour_work(
    email: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> list[dict[str, Any]]:
    target_email = _resolve_target_email(email, current_user)
    return LabourService.get_labour_work(target_email)


@router.post("/attendance", response_model=MessageResponse)
def save_labour_attendance(
    attendance: LabourAttendanceRequest,
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> dict[str, str]:
    _resolve_target_email(attendance.email, current_user)
    return LabourService.save_attendance(attendance)


@router.get("/attendance")
def labour_attendance(
    email: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> list[dict[str, Any]]:
    target_email = _resolve_target_email(email, current_user)
    return LabourService.get_labour_attendance(target_email)


@router.get("/salary")
def labour_salary(
    email: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> list[dict[str, Any]]:
    target_email = _resolve_target_email(email, current_user)
    return LabourService.get_labour_salary(target_email)


@router.get("/advances")
def labour_advances(
    email: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> list[dict[str, Any]]:
    target_email = _resolve_target_email(email, current_user)
    return LabourService.get_labour_advances(target_email)
