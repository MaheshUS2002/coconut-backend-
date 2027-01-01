"""End-to-end integration tests against real SQLite verifying all 9 requirements."""

from datetime import datetime, timedelta
import os
import sqlite3
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from app.core.config import settings
from app.core.database import initialize_database
from app.main import create_app
from app.services.auth_service import clear_login_rate_limits


@pytest.fixture
def live_client(tmp_path):
    """Create a TestClient backed by an isolated temporary SQLite database."""
    db_file = str(tmp_path / "integration_test.db")
    clear_login_rate_limits()
    with (
        patch.object(settings, "DB_MODE", "sqlite"),
        patch.object(settings, "SQLITE_PATH", db_file),
        patch.object(settings, "ADMIN_EMAIL", "admin@plantation.test"),
        patch.object(settings, "ADMIN_PASSWORD", "AdminPass123"),
        patch.object(settings, "ADMIN_NAME", "Seeded Admin"),
    ):
        initialize_database()
        app = create_app()
        with TestClient(app) as client:
            yield client, db_file


def test_registration_otp_bcrypt_and_admin_email_block(live_client) -> None:
    client, db_file = live_client
    captured_otp: list[str] = []

    def fake_send_reg_otp(recipient: str, otp: str, expire_minutes: int) -> None:
        captured_otp.append(otp)

    # 1. Cannot register using ADMIN_EMAIL
    admin_reg = client.post(
        "/api/labour/register",
        json={
            "name": "Fake Admin",
            "email": "admin@plantation.test",
            "password": "UserPass123",
            "confirm_password": "UserPass123",
        },
    )
    assert admin_reg.status_code == 403

    # 2. Register user (even if extra 'role': 'admin' is sent, it is ignored)
    with patch(
        "app.services.auth_service.EmailService.send_registration_otp",
        side_effect=fake_send_reg_otp,
    ):
        reg_res = client.post(
            "/api/labour/register",
            json={
                "name": "Alice",
                "email": "alice@example.com",
                "phone": "9876543210",
                "password": "UserPass123",
                "confirm_password": "UserPass123",
                "role": "admin",
            },
        )
    assert reg_res.status_code == 200
    assert len(captured_otp) == 1
    otp = captured_otp[0]

    # 3. Duplicate email returns 409
    dup_res = client.post(
        "/api/labour/register",
        json={
            "name": "Alice 2",
            "email": "alice@example.com",
            "password": "UserPass123",
            "confirm_password": "UserPass123",
        },
    )
    assert dup_res.status_code == 409

    # 4. Login before OTP verification is blocked (403)
    unverified_login = client.post(
        "/api/auth/login",
        json={"identifier": "alice@example.com", "password": "UserPass123"},
    )
    assert unverified_login.status_code == 403

    # 5. Resend OTP within 60s is blocked (429)
    resend_early = client.post(
        "/api/auth/resend-otp",
        json={"email": "alice@example.com", "purpose": "register", "role": "user"},
    )
    assert resend_early.status_code == 429

    # 6. Wrong OTP is rejected and counts attempts
    wrong_otp = "000000" if otp != "000000" else "999999"
    for _ in range(4):
        bad = client.post(
            "/api/auth/verify-register-otp",
            json={"email": "alice@example.com", "otp": wrong_otp},
        )
        assert bad.status_code == 400
    fifth = client.post(
        "/api/auth/verify-register-otp",
        json={"email": "alice@example.com", "otp": wrong_otp},
    )
    assert fifth.status_code == 400
    assert "Maximum OTP attempts" in fifth.json()["detail"]

    # 7. Simulate 61s elapsed and resend a fresh OTP, then verify
    conn = sqlite3.connect(db_file)
    old_ts = (datetime.utcnow() - timedelta(seconds=65)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("UPDATE password_reset_tokens SET created_at = ?", (old_ts,))
    conn.commit()

    with patch(
        "app.services.auth_service.EmailService.send_registration_otp",
        side_effect=fake_send_reg_otp,
    ):
        resend_ok = client.post(
            "/api/auth/resend-otp",
            json={"email": "alice@example.com", "purpose": "register", "role": "user"},
        )
    assert resend_ok.status_code == 200
    fresh_otp = captured_otp[-1]

    verify_ok = client.post(
        "/api/auth/verify-register-otp",
        json={"email": "alice@example.com", "otp": fresh_otp},
    )
    assert verify_ok.status_code == 200

    # 8. Confirm DB stores only bcrypt hash and NULL password_plain
    row = conn.execute(
        "SELECT password_hash, password_plain FROM labours WHERE email = ?",
        ("alice@example.com",),
    ).fetchone()
    conn.close()
    assert row is not None
    assert row[0].startswith("$2")
    assert row[1] is None

    # 9. Login succeeds and role is 'user', with default screens ['dashboard', 'assistant', 'profile']
    login_ok = client.post(
        "/api/auth/login",
        json={"identifier": "alice@example.com", "password": "UserPass123"},
    )
    assert login_ok.status_code == 200
    body = login_ok.json()
    assert body["role"] == "user"
    assert body["allowed_screens"] == ["dashboard", "assistant", "profile"]


def test_expired_otp_rejected(live_client) -> None:
    client, db_file = live_client
    with patch("app.services.auth_service.EmailService.send_registration_otp"):
        client.post(
            "/api/labour/register",
            json={
                "name": "Bob",
                "email": "bob@example.com",
                "password": "UserPass123",
                "confirm_password": "UserPass123",
            },
        )
    conn = sqlite3.connect(db_file)
    expired_ts = (datetime.utcnow() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("UPDATE password_reset_tokens SET expires_at = ?", (expired_ts,))
    conn.commit()
    conn.close()

    res = client.post(
        "/api/auth/verify-register-otp",
        json={"email": "bob@example.com", "otp": "123456"},
    )
    assert res.status_code == 400
    assert "expired" in res.json()["detail"].lower()


def test_private_chats_screen_access_rate_limit_and_logout(live_client) -> None:
    client, db_file = live_client

    # Create two verified users directly via admin
    admin_login = client.post(
        "/api/auth/login",
        json={
            "identifier": "admin@plantation.test",
            "password": "AdminPass123",
            "role": "admin",
        },
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    for idx, (name, email, phone) in enumerate(
        [
            ("User A", "usera@example.com", "9111111111"),
            ("User B", "userb@example.com", "9222222222"),
        ],
        start=1,
    ):
        r = client.post(
            "/api/admin/labours",
            headers=admin_headers,
            json={
                "name": name,
                "email": email,
                "phone": phone,
                "password": f"PassWord{idx}23",
            },
        )
        assert r.status_code == 200

    # Admin labours list must NOT contain password or hash
    labours_list = client.get("/api/admin/labours", headers=admin_headers).json()
    for item in labours_list:
        assert "password" not in item
        assert "password_hash" not in item

    token_a = client.post(
        "/api/auth/login",
        json={"identifier": "usera@example.com", "password": "PassWord123"},
    ).json()["access_token"]
    token_b = client.post(
        "/api/auth/login",
        json={"identifier": "userb@example.com", "password": "PassWord223"},
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A blocked from admin APIs -> 403
    assert client.get("/api/admin/responsibilities/users", headers=headers_a).status_code == 403

    # User A creates a private chat thread
    from langchain_core.messages import AIMessage
    from unittest.mock import MagicMock

    mock_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_llm
    mock_llm.invoke.return_value = AIMessage(content="Hello User A!")

    with (
        patch("app.services.assistant_service.settings.GEMINI_API_KEY", "fake-key"),
        patch("app.services.assistant_service.ChatGoogleGenerativeAI", return_value=mock_llm),
    ):
        chat_a = client.post(
            "/api/assistant/chat",
            headers=headers_a,
            json={"message": "Hi, my secret note"},
        )
    assert chat_a.status_code == 200
    thread_a = chat_a.json()["thread_id"]

    # User B cannot read User A's thread -> 403
    assert (
        client.get(f"/api/assistant/threads/{thread_a}/messages", headers=headers_b).status_code
        == 403
    )
    # User B cannot post into User A's thread -> 403
    assert (
        client.post(
            "/api/assistant/chat",
            headers=headers_b,
            json={"message": "Intrude", "thread_id": thread_a},
        ).status_code
        == 403
    )

    # Screen access: User A cannot access /api/labour/salary until admin enables 'salary'
    assert client.get("/api/labour/salary", headers=headers_a).status_code == 403
    user_a_id = next(u["id"] for u in labours_list if u["email"] == "usera@example.com")
    client.put(
        f"/api/admin/responsibilities/users/{user_a_id}",
        headers=admin_headers,
        json={"allowed_screens": ["dashboard", "assistant", "profile", "salary"]},
    )
    assert client.get("/api/labour/salary", headers=headers_a).status_code == 200

    # Admin deactivates User A -> User A is blocked on next request (403)
    client.patch(
        f"/api/admin/responsibilities/users/{user_a_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert client.get("/api/auth/me", headers=headers_a).status_code == 403

    # Logout revokes token -> subsequent request returns 401
    assert client.post("/api/auth/logout", headers=headers_b).status_code == 200
    assert client.get("/api/auth/me", headers=headers_b).status_code == 401

    # Login rate limiting -> 5 bad attempts then 429
    for _ in range(5):
        bad = client.post(
            "/api/auth/login",
            json={"identifier": "userb@example.com", "password": "WrongPassword1"},
        )
        assert bad.status_code == 401
    locked = client.post(
        "/api/auth/login",
        json={"identifier": "userb@example.com", "password": "WrongPassword1"},
    )
    assert locked.status_code == 429
