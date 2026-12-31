"""AI Assistant routes with LangGraph HITL approval."""

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_any_user
from app.schemas.assistant import (
    AssistantApprovalRequest,
    AssistantChatRequest,
    AssistantResponse,
)
from app.services.assistant_service import AssistantService

router = APIRouter(prefix="/api/assistant", tags=["AI Assistant"])


@router.post("/chat", response_model=AssistantResponse)
def chat_with_assistant(
    payload: AssistantChatRequest,
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> AssistantResponse:
    """Send a message to the Gemini LangGraph assistant."""
    return AssistantService.chat(
        current_user=current_user,
        message=payload.message,
        thread_id=payload.thread_id,
    )


@router.post("/approve", response_model=AssistantResponse)
def approve_assistant_action(
    payload: AssistantApprovalRequest,
    current_user: AuthenticatedUser = Depends(require_any_user),
) -> AssistantResponse:
    """Approve or reject a paused HITL data-entry tool call."""
    return AssistantService.approve(
        current_user=current_user,
        thread_id=payload.thread_id,
        approved=payload.approved,
        reason=payload.reason,
    )
