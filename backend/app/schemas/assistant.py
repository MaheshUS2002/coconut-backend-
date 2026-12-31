"""Pydantic schemas for the LangChain/LangGraph Gemini AI Assistant with HITL approval."""

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

from app.schemas.common import validate_non_empty_text


class AssistantChatRequest(BaseModel):
    """User message sent to the AI assistant."""

    message: str = Field(..., min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, max_length=128)

    @field_validator("message")
    @classmethod
    def check_message(cls, v: str) -> str:
        return validate_non_empty_text(v, "Message")


class PendingToolApproval(BaseModel):
    """Details of a write/save tool call awaiting human-in-the-loop approval."""

    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any]
    summary: str


class AssistantResponse(BaseModel):
    """Response from the AI assistant, either completed or awaiting HITL approval."""

    status: Literal["completed", "approval_required"]
    thread_id: str
    reply: str
    pending_approvals: list[PendingToolApproval] = Field(default_factory=list)


class AssistantApprovalRequest(BaseModel):
    """Human-in-the-loop approval or rejection decision for a paused thread."""

    thread_id: str = Field(..., min_length=1, max_length=128)
    approved: bool
    reason: str = Field(default="", max_length=500)
