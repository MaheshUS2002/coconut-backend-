"""Pydantic request and response schemas with strict validation."""

from app.schemas.auth import (
    AdminLoginRequest,
    AdminRegisterRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LabourLoginRequest,
    LabourRegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UnifiedLoginRequest,
    UserInfoResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.schemas.coconut import CoconutDailyUpdateRequest
from app.schemas.common import HealthResponse, MessageResponse
from app.schemas.farm import FarmRequest
from app.schemas.labour import (
    LabourAdminUpdateRequest,
    LabourAdvanceRequest,
    LabourAttendanceRequest,
    LabourMailRequest,
    LabourProfileUpdateRequest,
    LabourSalaryRequest,
    WorkAssignmentRequest,
)
from app.schemas.report import AdminReportResponse
from app.schemas.vehicle import (
    VehicleExpenseIdsRequest,
    VehicleExpenseRequest,
    VehicleRequest,
)

__all__ = [
    "MessageResponse",
    "HealthResponse",
    "AdminRegisterRequest",
    "LabourRegisterRequest",
    "UnifiedLoginRequest",
    "AdminLoginRequest",
    "LabourLoginRequest",
    "ForgotPasswordRequest",
    "VerifyOtpRequest",
    "VerifyOtpResponse",
    "ResetPasswordRequest",
    "ChangePasswordRequest",
    "TokenResponse",
    "UserInfoResponse",
    "LabourAdminUpdateRequest",
    "LabourProfileUpdateRequest",
    "LabourMailRequest",
    "WorkAssignmentRequest",
    "LabourAttendanceRequest",
    "LabourSalaryRequest",
    "LabourAdvanceRequest",
    "FarmRequest",
    "VehicleRequest",
    "VehicleExpenseRequest",
    "VehicleExpenseIdsRequest",
    "CoconutDailyUpdateRequest",
    "AdminReportResponse",
]
