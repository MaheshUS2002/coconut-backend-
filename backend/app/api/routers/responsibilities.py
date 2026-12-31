"""Admin-only routes for managing user screen responsibilities."""

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_admin
from app.schemas.responsibility import (
    ScreenDefinition,
    UpdateUserResponsibilitiesRequest,
    UserResponsibilityItem,
)
from app.services.responsibility_service import ResponsibilityService

router = APIRouter(
    prefix="/api/admin/responsibilities",
    tags=["Admin - Responsibilities"],
    dependencies=[Depends(require_admin)],
)


@router.get("/screens", response_model=list[ScreenDefinition])
def list_available_screens() -> list[ScreenDefinition]:
    """List all assignable screens in the application."""
    return ResponsibilityService.get_screen_catalog()


@router.get("/users", response_model=list[UserResponsibilityItem])
def list_users_responsibilities() -> list[UserResponsibilityItem]:
    """List all users and their currently assigned screen permissions."""
    return ResponsibilityService.list_users_with_responsibilities()


@router.put("/users/{labour_id}", response_model=UserResponsibilityItem)
def update_user_responsibilities(
    labour_id: int,
    payload: UpdateUserResponsibilitiesRequest,
    current_admin: AuthenticatedUser = Depends(require_admin),
) -> UserResponsibilityItem:
    """Grant or revoke screen access for a specific user (Admin only)."""
    return ResponsibilityService.update_user_responsibilities(
        labour_id=labour_id,
        payload=payload,
        admin_email=current_admin.email,
    )
