"""Business logic for role-based screen access and admin-managed responsibilities."""

import json
from typing import Any

from app.core.exceptions import NotFoundError
from app.repositories.responsibility_repository import ResponsibilityRepository
from app.repositories.user_repository import LabourRepository
from app.schemas.responsibility import (
    ScreenDefinition,
    UpdateUserResponsibilitiesRequest,
    UserResponsibilityItem,
)

ADMIN_ALL_SCREENS: list[str] = [
    "dashboard",
    "assistant",
    "profile",
    "labours",
    "work_assignments",
    "attendance",
    "payments",
    "advances",
    "farms",
    "vehicles",
    "coconut_updates",
    "reports",
    "responsibilities",
]

DEFAULT_USER_SCREENS: list[str] = [
    "dashboard",
    "assistant",
    "profile",
]

SCREEN_CATALOG: list[ScreenDefinition] = [
    ScreenDefinition(
        key="dashboard",
        label="Dashboard",
        description="Overview metrics and quick actions",
        category="User",
    ),
    ScreenDefinition(
        key="assistant",
        label="AI Assistant",
        description="Private Gemini AI assistant with search & HITL data entry",
        category="User",
    ),
    ScreenDefinition(
        key="profile",
        label="Profile",
        description="View and update your profile details",
        category="User",
    ),
    ScreenDefinition(
        key="my_work",
        label="My Work",
        description="View assigned tree climbing & loading tasks",
        category="User",
    ),
    ScreenDefinition(
        key="attendance",
        label="Attendance",
        description="Mark and view attendance records",
        category="User",
    ),
    ScreenDefinition(
        key="salary",
        label="My Salary",
        description="View credited and debited salary history",
        category="User",
    ),
    ScreenDefinition(
        key="advances",
        label="Advances",
        description="View or manage labour advances",
        category="User",
    ),
    ScreenDefinition(
        key="labours",
        label="Manage Labours",
        description="Create, edit, delete labours and send email reminders",
        category="Management",
    ),
    ScreenDefinition(
        key="work_assignments",
        label="Assign Work",
        description="Assign daily work schedules to labours",
        category="Management",
    ),
    ScreenDefinition(
        key="payments",
        label="Payments & Salaries",
        description="Record and view all labour payments",
        category="Management",
    ),
    ScreenDefinition(
        key="farms",
        label="Farms",
        description="Manage plantation farms and owner advances",
        category="Operations",
    ),
    ScreenDefinition(
        key="vehicles",
        label="Vehicles & Expenses",
        description="Manage vehicles, insurance/FC PDFs, and expenses",
        category="Operations",
    ),
    ScreenDefinition(
        key="coconut_updates",
        label="Coconut Daily Updates",
        description="Track daily coconut cost, expenses, market & profit",
        category="Operations",
    ),
    ScreenDefinition(
        key="reports",
        label="Reports",
        description="View plantation-wide summary reports",
        category="Analytics",
    ),
]


class ResponsibilityService:
    """Manages screen access permissions and account status for admins and users."""

    @staticmethod
    def get_screen_catalog() -> list[ScreenDefinition]:
        return SCREEN_CATALOG

    @staticmethod
    def get_allowed_screens_for_user(role: str, email: str) -> list[str]:
        if role == "admin":
            return list(ADMIN_ALL_SCREENS)
        record = ResponsibilityRepository.get_by_email(email.strip().lower())
        if record and record.get("allowed_screens"):
            try:
                parsed = json.loads(record["allowed_screens"])
                if isinstance(parsed, list) and parsed:
                    return [str(item) for item in parsed]
            except (json.JSONDecodeError, TypeError):
                pass
        return list(DEFAULT_USER_SCREENS)

    @classmethod
    def list_users_with_responsibilities(cls) -> list[UserResponsibilityItem]:
        rows: list[dict[str, Any]] = ResponsibilityRepository.list_all_with_labours()
        items: list[UserResponsibilityItem] = []
        for row in rows:
            screens = list(DEFAULT_USER_SCREENS)
            if row.get("allowed_screens"):
                try:
                    parsed = json.loads(row["allowed_screens"])
                    if isinstance(parsed, list) and parsed:
                        screens = [str(item) for item in parsed]
                except (json.JSONDecodeError, TypeError):
                    pass
            items.append(
                UserResponsibilityItem(
                    id=row["id"],
                    name=row["name"],
                    email=row["email"],
                    phone=row["phone"],
                    is_active=bool(row.get("is_active", 1)),
                    is_verified=bool(row.get("is_verified", 1)),
                    allowed_screens=screens,
                    updated_by=row.get("updated_by"),
                )
            )
        return items

    @staticmethod
    def update_user_responsibilities(
        labour_id: int,
        payload: UpdateUserResponsibilitiesRequest,
        admin_email: str,
    ) -> UserResponsibilityItem:
        labour = LabourRepository.get_by_id(labour_id)
        if labour is None:
            raise NotFoundError("User not found")

        ResponsibilityRepository.upsert(
            labour_email=labour["email"],
            allowed_screens_json=json.dumps(payload.allowed_screens),
            updated_by=admin_email,
        )
        return UserResponsibilityItem(
            id=labour["id"],
            name=labour["name"],
            email=labour["email"],
            phone=labour["phone"],
            is_active=bool(labour.get("is_active", 1)),
            is_verified=bool(labour.get("is_verified", 1)),
            allowed_screens=payload.allowed_screens,
            updated_by=admin_email,
        )

    @classmethod
    def update_user_status(
        cls,
        labour_id: int,
        is_active: bool,
    ) -> UserResponsibilityItem:
        updated = LabourRepository.set_active(labour_id, is_active)
        if updated == 0:
            raise NotFoundError("User not found")
        labour = LabourRepository.get_by_id(labour_id)
        assert labour is not None
        screens = cls.get_allowed_screens_for_user("user", labour["email"])
        return UserResponsibilityItem(
            id=labour["id"],
            name=labour["name"],
            email=labour["email"],
            phone=labour["phone"],
            is_active=bool(labour.get("is_active", 1)),
            is_verified=bool(labour.get("is_verified", 1)),
            allowed_screens=screens,
            updated_by=None,
        )
