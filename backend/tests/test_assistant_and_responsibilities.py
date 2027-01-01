"""Tests for admin screen responsibilities and LangGraph HITL AI assistant."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest

from app.core.security import create_access_token
from app.main import create_app


@pytest.fixture
def client():
    with (
        patch("app.main.initialize_database"),
        patch("app.repositories.user_repository.RevokedTokenRepository.is_revoked", return_value=False),
        patch(
            "app.repositories.user_repository.LabourRepository.get_by_id",
            return_value={"id": 2, "is_active": 1},
        ),
    ):
        app = create_app()
        with TestClient(app) as test_client:
            yield test_client


@pytest.fixture
def admin_headers() -> dict[str, str]:
    token = create_access_token(
        subject=1,
        role="admin",
        email="admin@plantation.com",
        name="Chief Admin",
        phone="9999999999",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def labour_headers() -> dict[str, str]:
    token = create_access_token(
        subject=2,
        role="labour",
        email="raju@plantation.com",
        name="Raju",
        phone="8888888888",
    )
    return {"Authorization": f"Bearer {token}"}


def test_responsibilities_admin_only_and_update(
    client: TestClient,
    admin_headers: dict[str, str],
    labour_headers: dict[str, str],
) -> None:
    # Labour cannot access responsibilities -> 403
    assert client.get("/api/admin/responsibilities/users", headers=labour_headers).status_code == 403

    # Admin can list screens
    screens_res = client.get("/api/admin/responsibilities/screens", headers=admin_headers)
    assert screens_res.status_code == 200
    assert any(s["key"] == "farms" for s in screens_res.json())

    # Admin cannot assign 'responsibilities' screen to a labour -> 422
    invalid_res = client.put(
        "/api/admin/responsibilities/users/2",
        headers=admin_headers,
        json={"allowed_screens": ["dashboard", "responsibilities"]},
    )
    assert invalid_res.status_code == 422

    # Admin grants 'farms' to labour -> 200
    fake_labour = {
        "id": 2,
        "name": "Raju",
        "email": "raju@plantation.com",
        "phone": "8888888888",
    }
    with (
        patch("app.services.responsibility_service.LabourRepository.get_by_id", return_value=fake_labour),
        patch("app.services.responsibility_service.ResponsibilityRepository.upsert") as mock_upsert,
    ):
        ok_res = client.put(
            "/api/admin/responsibilities/users/2",
            headers=admin_headers,
            json={"allowed_screens": ["dashboard", "my_work", "farms", "assistant"]},
        )
        assert ok_res.status_code == 200
        assert "farms" in ok_res.json()["allowed_screens"]
        mock_upsert.assert_called_once()


def test_assistant_hitl_approval_and_rejection_flow(
    client: TestClient,
    labour_headers: dict[str, str],
) -> None:
    from langchain_core.messages import AIMessage

    # Simulate Gemini deciding to call a write tool `save_my_attendance`
    ai_tool_call = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "save_my_attendance",
                "args": {
                    "attendance_date": "2026-12-31",
                    "work_type": "Tree Climber",
                    "status": "Present",
                },
                "id": "call_hitl_1",
                "type": "tool_call",
            }
        ],
    )
    ai_final_reply = AIMessage(content="Your attendance has been saved successfully.")

    mock_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_llm
    mock_llm.invoke.side_effect = [ai_tool_call, ai_final_reply]

    with (
        patch("app.services.assistant_service.settings.GEMINI_API_KEY", "fake-gemini-key"),
        patch("app.services.assistant_service.ChatGoogleGenerativeAI", return_value=mock_llm),
        patch("app.services.assistant_service.ChatRepository.create_thread"),
        patch("app.services.assistant_service.ChatRepository.add_message"),
        patch(
            "app.services.assistant_service.ChatRepository.get_thread",
            return_value={"thread_id": "t1", "user_id": 2, "user_role": "user"},
        ),
        patch(
            "app.services.assistant_service.ResponsibilityService.get_allowed_screens_for_user",
            return_value=["dashboard", "attendance", "assistant"],
        ),
        patch(
            "app.services.assistant_service.LabourService.save_attendance",
            return_value={"message": "Attendance saved"},
        ) as mock_save,
    ):
        # Step 1: Chat triggers HITL interrupt before saving
        chat_res = client.post(
            "/api/assistant/chat",
            headers=labour_headers,
            json={"message": "Mark my attendance today as Tree Climber Present"},
        )
        assert chat_res.status_code == 200
        chat_data = chat_res.json()
        assert chat_data["status"] == "approval_required"
        assert chat_data["pending_approvals"][0]["tool_name"] == "save_my_attendance"
        mock_save.assert_not_called()

        # Step 2: User approves -> LangGraph resumes and saves!
        approve_res = client.post(
            "/api/assistant/approve",
            headers=labour_headers,
            json={"thread_id": chat_data["thread_id"], "approved": True},
        )
        assert approve_res.status_code == 200
        approve_data = approve_res.json()
        assert approve_data["status"] == "completed"
        assert "saved" in approve_data["reply"].lower()
        mock_save.assert_called_once()
