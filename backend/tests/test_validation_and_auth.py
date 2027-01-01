"""Tests for Pydantic validation, JWT/RBAC security, and API endpoints."""

from datetime import datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.core.security import create_access_token, hash_password, hash_token, verify_password
from app.main import create_app
from app.schemas.auth import (
    AdminRegisterRequest,
    ChangePasswordRequest,
    ResetPasswordRequest,
    UnifiedLoginRequest,
)
from app.schemas.coconut import CoconutDailyUpdateRequest
from app.schemas.farm import FarmRequest
from app.schemas.labour import LabourSalaryRequest, WorkAssignmentRequest
from app.schemas.vehicle import VehicleRequest


@pytest.fixture
def client():
    """Create a FastAPI TestClient with database startup mocked for unit tests."""
    with (
        patch("app.main.initialize_database"),
        patch("app.repositories.user_repository.RevokedTokenRepository.is_revoked", return_value=False),
        patch(
            "app.repositories.user_repository.LabourRepository.get_by_id",
            return_value={"id": 1, "is_active": 1},
        ),
        patch(
            "app.services.responsibility_service.ResponsibilityService.get_allowed_screens_for_user",
            return_value=["dashboard", "assistant", "profile"],
        ),
    ):
        app = create_app()
        with TestClient(app) as test_client:
            yield test_client


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_password_hashing_and_verification() -> None:
    pwd_hash, salt = hash_password("StrongPass123")
    assert verify_password("StrongPass123", pwd_hash, salt) is True
    assert verify_password("WrongPass123", pwd_hash, salt) is False


def test_pydantic_email_and_phone_validation() -> None:
    with pytest.raises(ValidationError):
        AdminRegisterRequest(
            name="Admin",
            email="not-an-email",
            phone="9876543210",
            password="Password123",
        )

    with pytest.raises(ValidationError):
        AdminRegisterRequest(
            name="Admin",
            email="admin@example.com",
            phone="123",
            password="Password123",
        )

    valid = AdminRegisterRequest(
        name="  Admin User ",
        email=" ADMIN@Example.COM ",
        phone=" +91 98765-43210 ",
        password="Password123",
    )
    assert valid.name == "Admin User"
    assert valid.email == "admin@example.com"
    assert valid.phone == "+919876543210"


def test_pydantic_reset_password_and_change_password_validation() -> None:
    with pytest.raises(ValidationError):
        ResetPasswordRequest(
            email="user@example.com",
            role="labour",
            otp="123456",
            new_password="Password123",
            confirm_password="DifferentPassword123",
        )

    with pytest.raises(ValidationError):
        ResetPasswordRequest(
            email="user@example.com",
            role="labour",
            new_password="Password123",
            confirm_password="Password123",
        )

    with pytest.raises(ValidationError):
        ChangePasswordRequest(
            current_password="SamePassword123",
            new_password="SamePassword123",
            confirm_password="SamePassword123",
        )


def test_pydantic_domain_validators() -> None:
    with pytest.raises(ValidationError):
        WorkAssignmentRequest(
            email="labour@example.com",
            work_type="Invalid Role",  # type: ignore[arg-type]
            work_date="2026-12-31",
        )

    with pytest.raises(ValidationError):
        FarmRequest(
            farm_name="Green Farm",
            owner_name="Owner",
            advance_amount=-50,
            advance_date="2026-12-31",
        )

    with pytest.raises(ValidationError):
        VehicleRequest(
            vehicle_name="Truck",
            vehicle_number="tn01ab1234",
            owner_name="Owner",
            insurance_start_date="2026-12-31",
            insurance_close_date="2026-01-01",
        )

    with pytest.raises(ValidationError):
        CoconutDailyUpdateRequest(
            update_date="31-12-2026",
            coconut_amount=100,
            daily_expense=50,
            market_amount=200,
        )

    salary = LabourSalaryRequest(
        email="labour@example.com",
        amount=500,
        payment_date="2026-12-31",
        transaction_type="credited",
    )
    assert salary.transaction_type == "Credited"


def test_rbac_protection_on_admin_and_labour_routes(client: TestClient) -> None:
    # Unauthenticated request to admin route -> 401
    assert client.get("/api/admin/labours").status_code == 401

    # Labour token on admin route -> 403
    labour_token = create_access_token(
        subject=1,
        role="user",
        email="labour@example.com",
        name="Labour One",
        phone="9876543210",
    )
    response = client.get(
        "/api/admin/labours",
        headers={"Authorization": f"Bearer {labour_token}"},
    )
    assert response.status_code == 403

    # User trying to read another user's profile -> 403
    with (
        patch("app.repositories.user_repository.RevokedTokenRepository.is_revoked", return_value=False),
        patch("app.repositories.user_repository.LabourRepository.get_by_id", return_value={"id": 1, "is_active": 1}),
    ):
        other_profile = client.get(
            "/api/labour/profile?email=someoneelse@example.com",
            headers={"Authorization": f"Bearer {labour_token}"},
        )
        assert other_profile.status_code == 403


def test_unified_login_and_auth_me(client: TestClient) -> None:
    pwd_hash, salt = hash_password("AdminPass123")
    fake_admin = {
        "id": 1,
        "name": "Boss Admin",
        "email": "boss@example.com",
        "phone": "9876543210",
        "password_hash": pwd_hash,
        "password_salt": salt,
    }

    with patch("app.services.auth_service.AdminRepository.get_by_email", return_value=fake_admin):
        login_res = client.post(
            "/api/auth/login",
            json={
                "identifier": "boss@example.com",
                "password": "AdminPass123",
                "role": "admin",
            },
        )
        assert login_res.status_code == 200
        body = login_res.json()
        assert body["role"] == "admin"
        assert body["token_type"] == "bearer"

        me_res = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        )
        assert me_res.status_code == 200
        assert me_res.json()["email"] == "boss@example.com"
        assert me_res.json()["role"] == "admin"


def test_forgot_password_otp_and_reset_flow(client: TestClient) -> None:
    pwd_hash, salt = hash_password("OldPass123")
    fake_labour = {
        "id": 10,
        "name": "Worker",
        "email": "worker@example.com",
        "phone": "9876543210",
        "password_hash": pwd_hash,
        "password_salt": salt,
    }
    stored_token = {
        "id": 5,
        "email": "worker@example.com",
        "role": "labour",
        "otp_hash": hash_token("123456"),
        "reset_token_hash": None,
        "expires_at": datetime.utcnow() + timedelta(minutes=10),
        "used": 0,
    }

    with (
        patch("app.services.auth_service.LabourRepository.get_by_email", return_value=fake_labour),
        patch("app.services.auth_service.generate_otp", return_value="123456"),
        patch("app.services.auth_service.PasswordResetRepository.invalidate_active_tokens"),
        patch("app.services.auth_service.PasswordResetRepository.create_token"),
        patch("app.services.auth_service.EmailService.send_password_reset_otp") as mock_send,
    ):
        res = client.post(
            "/api/auth/forgot-password",
            json={"email": "worker@example.com", "role": "labour"},
        )
        assert res.status_code == 200
        mock_send.assert_called_once()

    with (
        patch(
            "app.services.auth_service.PasswordResetRepository.get_latest_valid_token",
            return_value=stored_token,
        ),
        patch("app.services.auth_service.PasswordResetRepository.save_reset_token") as mock_save,
    ):
        verify_res = client.post(
            "/api/auth/verify-otp",
            json={"email": "worker@example.com", "role": "labour", "otp": "123456"},
        )
        assert verify_res.status_code == 200
        reset_token = verify_res.json()["reset_token"]
        mock_save.assert_called_once()
        stored_token["reset_token_hash"] = hash_token(reset_token)

    with (
        patch(
            "app.services.auth_service.PasswordResetRepository.get_latest_valid_token",
            return_value=stored_token,
        ),
        patch("app.services.auth_service.LabourRepository.update_password", return_value=1) as mock_upd,
        patch("app.services.auth_service.PasswordResetRepository.mark_used") as mock_used,
    ):
        reset_res = client.post(
            "/api/auth/reset-password",
            json={
                "email": "worker@example.com",
                "role": "labour",
                "reset_token": reset_token,
                "new_password": "NewStrongPass123",
                "confirm_password": "NewStrongPass123",
            },
        )
        assert reset_res.status_code == 200
        mock_upd.assert_called_once()
        mock_used.assert_called_once_with(5)
