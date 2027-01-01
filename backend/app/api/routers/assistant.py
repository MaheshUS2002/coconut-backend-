"""AI Assistant routes with LangGraph HITL approval and strict per-user chat privacy."""

from typing import Any
from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_screen
from app.schemas.assistant import (
    AssistantApprovalRequest,
    AssistantChatRequest,
    AssistantResponse,
)
from app.services.assistant_service import AssistantService

router = APIRouter(
    prefix="/api/assistant",
    tags=["AI Assistant"],
    dependencies=[Depends(require_screen("assistant"))],
)


@router.get("/threads")
def list_my_threads(
    current_user: AuthenticatedUser = Depends(require_screen("assistant")),
) -> list[dict[str, Any]]:
    """List only the authenticated user's private chat threads."""
    return AssistantService.list_threads(current_user)


@router.get("/threads/{thread_id}/messages")
def list_thread_messages(
    thread_id: str,
    current_user: AuthenticatedUser = Depends(require_screen("assistant")),
) -> list[dict[str, Any]]:
    """Fetch messages for a chat thread owned by the authenticated user."""
    return AssistantService.get_thread_messages(current_user, thread_id)


@router.post("/chat", response_model=AssistantResponse)
def chat_with_assistant(
    payload: AssistantChatRequest,
    current_user: AuthenticatedUser = Depends(require_screen("assistant")),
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
    current_user: AuthenticatedUser = Depends(require_screen("assistant")),
) -> AssistantResponse:
    """Approve or reject a paused HITL data-entry tool call."""
    return AssistantService.approve(
        current_user=current_user,
        thread_id=payload.thread_id,
        approved=payload.approved,
        reason=payload.reason,
    )
