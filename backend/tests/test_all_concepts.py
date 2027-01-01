"""Comprehensive scenario tests covering every concept and endpoint in the API."""

import base64
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from app.core.security import create_access_token, hash_password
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
        patch(
            "app.services.responsibility_service.ResponsibilityService.get_allowed_screens_for_user",
            return_value=["dashboard", "profile", "my_work", "attendance", "salary", "advances", "assistant"],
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


# ---------------------------------------------------------------------------
# 1. Registration, Login & Password Management
# ---------------------------------------------------------------------------

def test_admin_and_labour_registration_and_login(
    client: TestClient,
    admin_headers: dict[str, str],
    labour_headers: dict[str, str],
) -> None:
    from app.core.config import settings

    # Admin credentials must not be hardcoded in source; verify settings attributes exist
    assert hasattr(settings, "ADMIN_EMAIL")
    assert hasattr(settings, "ADMIN_PASSWORD")

    unauth_res = client.post(
        "/api/admin/register",
        json={
            "name": "Rogue Admin",
            "email": "rogue@plantation.com",
            "phone": "9999999999",
            "password": "AdminPassword123",
        },
    )
    assert unauth_res.status_code == 401

    labour_reg_res = client.post(
        "/api/admin/register",
        headers=labour_headers,
        json={
            "name": "Rogue Admin",
            "email": "rogue@plantation.com",
            "phone": "9999999999",
            "password": "AdminPassword123",
        },
    )
    assert labour_reg_res.status_code == 403

    with patch("app.services.auth_service.AdminRepository.create") as mock_create:
        res = client.post(
            "/api/admin/register",
            headers=admin_headers,
            json={
                "name": "Chief Admin",
                "email": "admin@plantation.com",
                "phone": "9999999999",
                "password": "AdminPassword123",
            },
        )
        assert res.status_code == 200
        assert res.json()["message"] == "Admin registration successful"
        mock_create.assert_called_once()

    pwd_hash, salt = hash_password("LabourPass123")
    fake_labour = {
        "id": 2,
        "name": "Raju",
        "email": "raju@plantation.com",
        "phone": "8888888888",
        "password_hash": pwd_hash,
        "password_salt": salt,
    }
    with (
        patch("app.services.auth_service.LabourRepository.get_by_phone", return_value=fake_labour),
        patch("app.services.responsibility_service.ResponsibilityRepository.get_by_email", return_value=None),
    ):
        res = client.post(
            "/api/labour/login",
            json={"phone": "8888888888", "password": "LabourPass123"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["role"] == "user"
        assert data["email"] == "raju@plantation.com"

    # Unified login auto-detecting user by phone
    with (
        patch("app.services.auth_service.LabourRepository.get_by_phone", return_value=fake_labour),
        patch("app.services.responsibility_service.ResponsibilityRepository.get_by_email", return_value=None),
    ):
        res = client.post(
            "/api/auth/login",
            json={"identifier": "8888888888", "password": "LabourPass123"},
        )
        assert res.status_code == 200
        assert res.json()["role"] == "user"


def test_change_password_flow(client: TestClient, admin_headers: dict[str, str]) -> None:
    pwd_hash, salt = hash_password("OldAdminPass123")
    fake_admin = {
        "id": 1,
        "name": "Chief Admin",
        "email": "admin@plantation.com",
        "phone": "9999999999",
        "password_hash": pwd_hash,
        "password_salt": salt,
    }
    with (
        patch("app.services.auth_service.AdminRepository.get_by_id", return_value=fake_admin),
        patch("app.services.auth_service.AdminRepository.update_password") as mock_upd,
    ):
        # Wrong current password -> 400
        bad_res = client.post(
            "/api/auth/change-password",
            headers=admin_headers,
            json={
                "current_password": "WrongPassword123",
                "new_password": "NewAdminPass123",
                "confirm_password": "NewAdminPass123",
            },
        )
        assert bad_res.status_code == 400

        # Valid change -> 200
        ok_res = client.post(
            "/api/auth/change-password",
            headers=admin_headers,
            json={
                "current_password": "OldAdminPass123",
                "new_password": "NewAdminPass123",
                "confirm_password": "NewAdminPass123",
            },
        )
        assert ok_res.status_code == 200
        mock_upd.assert_called_once()


# ---------------------------------------------------------------------------
# 2. Admin Labour CRUD, Mail, Work, Salary, Advances & Reports
# ---------------------------------------------------------------------------

def test_admin_labour_crud_and_mail(client: TestClient, admin_headers: dict[str, str]) -> None:
    with patch("app.services.labour_service.LabourRepository.create"):
        res = client.post(
            "/api/admin/labours",
            headers=admin_headers,
            json={
                "name": "Raju",
                "email": "raju@plantation.com",
                "phone": "8888888888",
                "password": "LabourPass123",
            },
        )
        assert res.status_code == 200

    with patch(
        "app.services.labour_service.LabourRepository.list_all",
        return_value=[
            {
                "id": 2,
                "name": "Raju",
                "email": "raju@plantation.com",
                "phone": "8888888888",
                "is_verified": 1,
                "is_active": 1,
            }
        ],
    ):
        res = client.get("/api/admin/labours", headers=admin_headers)
        assert res.status_code == 200
        assert "password" not in res.json()[0]

    with patch("app.services.labour_service.LabourRepository.update_by_admin", return_value=1):
        res = client.put(
            "/api/admin/labours/2",
            headers=admin_headers,
            json={"name": "Raju K", "phone": "8888888888", "password": "NewPass1234"},
        )
        assert res.status_code == 200

    with patch("app.services.labour_service.LabourRepository.delete", return_value=0):
        res = client.delete("/api/admin/labours/999", headers=admin_headers)
        assert res.status_code == 404

    with patch(
        "app.services.email_service.EmailService.send_labour_work_reminder",
        return_value={"message": "Email sent successfully", "recipient": "raju@plantation.com"},
    ):
        res = client.post(
            "/api/admin/labours/send-mail",
            headers=admin_headers,
            json={"email": "raju@plantation.com"},
        )
        assert res.status_code == 200


def test_admin_work_salary_advances_and_reports(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    with (
        patch("app.services.labour_service.WorkAssignmentRepository.create"),
        patch("app.services.labour_service.LabourRepository.update_assigned_work"),
    ):
        res = client.post(
            "/api/admin/work",
            headers=admin_headers,
            json={
                "email": "raju@plantation.com",
                "work_type": "Tree Climber",
                "work_date": "2026-12-31",
                "location": "Pollachi",
            },
        )
        assert res.status_code == 200

    with patch("app.services.labour_service.SalaryRepository.create"):
        res = client.post(
            "/api/admin/salary",
            headers=admin_headers,
            json={
                "email": "raju@plantation.com",
                "amount": 1200,
                "payment_date": "2026-12-31",
                "status": "Paid",
                "transaction_type": "Credited",
                "note": "Daily wages",
            },
        )
        assert res.status_code == 200

    with patch("app.services.labour_service.AdvanceRepository.create"):
        res = client.post(
            "/api/admin/advances",
            headers=admin_headers,
            json={
                "email": "raju@plantation.com",
                "amount": 500,
                "advance_date": "2026-12-31",
                "advance_time": "09:30",
                "note": "Morning advance",
            },
        )
        assert res.status_code == 200

    summary = {
        "total_labours": 5,
        "total_farms": 3,
        "attendance_records": 20,
        "present_records": 18,
        "total_payments": 15000.0,
        "paid_payments": 10,
        "pending_payments": 2,
    }
    with patch("app.services.report_service.ReportRepository.get_admin_summary", return_value=summary):
        res = client.get("/api/admin/reports", headers=admin_headers)
        assert res.status_code == 200
        assert res.json()["total_payments"] == 15000.0


# ---------------------------------------------------------------------------
# 3. Labour Portal Endpoints
# ---------------------------------------------------------------------------

def test_labour_portal_endpoints(client: TestClient, labour_headers: dict[str, str]) -> None:
    fake_profile = {
        "id": 2,
        "name": "Raju",
        "email": "raju@plantation.com",
        "phone": "8888888888",
        "profile_picture": "",
        "assigned_work": "Tree Climber",
    }
    with patch("app.services.labour_service.LabourRepository.get_by_email", return_value=fake_profile):
        res = client.get("/api/labour/profile", headers=labour_headers)
        assert res.status_code == 200
        assert res.json()["name"] == "Raju"

    with patch("app.services.labour_service.AttendanceRepository.upsert"):
        res = client.post(
            "/api/labour/attendance",
            headers=labour_headers,
            json={
                "email": "raju@plantation.com",
                "attendance_date": "2026-12-31",
                "work_type": "Tree Climber",
                "status": "Present",
            },
        )
        assert res.status_code == 200

    with patch(
        "app.services.labour_service.AdvanceRepository.list_by_email",
        return_value=[{"amount": 500, "advance_date": "2026-12-31", "advance_time": "09:30", "note": ""}],
    ):
        res = client.get("/api/labour/advances", headers=labour_headers)
        assert res.status_code == 200
        assert res.json()[0]["amount"] == 500.0


# ---------------------------------------------------------------------------
# 4. Farms, Vehicles, Vehicle Expenses & Coconut Daily Updates
# ---------------------------------------------------------------------------

def test_farms_lifecycle(client: TestClient, admin_headers: dict[str, str]) -> None:
    with patch("app.services.farm_service.FarmRepository.create"):
        res = client.post(
            "/api/admin/farms",
            headers=admin_headers,
            json={
                "farm_name": "Green Valley",
                "owner_name": "Suresh",
                "place": "Pollachi",
                "advance_amount": 25000,
                "advance_date": "2026-12-31",
            },
        )
        assert res.status_code == 200

    with patch("app.services.farm_service.FarmRepository.update", return_value=1):
        res = client.put(
            "/api/admin/farms/1",
            headers=admin_headers,
            json={
                "farm_name": "Green Valley Updated",
                "owner_name": "Suresh",
                "place": "Pollachi",
                "advance_amount": 30000,
                "advance_date": "2026-12-31",
            },
        )
        assert res.status_code == 200

    with patch("app.services.farm_service.FarmRepository.delete", return_value=1):
        res = client.delete("/api/admin/farms/1", headers=admin_headers)
        assert res.status_code == 200


def test_vehicles_pdfs_and_expenses(client: TestClient, admin_headers: dict[str, str]) -> None:
    with (
        patch("app.services.vehicle_service.VehicleRepository.exists_by_number", return_value=False),
        patch("app.services.vehicle_service.VehicleRepository.create"),
    ):
        res = client.post(
            "/api/admin/vehicles",
            headers=admin_headers,
            json={
                "vehicle_name": "Eicher",
                "vehicle_number": "tn41ab1234",
                "owner_name": "Mahesh",
                "insurance_start_date": "2026-01-01",
                "insurance_close_date": "2026-12-31",
            },
        )
        assert res.status_code == 200
        assert res.json()["vehicle_number"] == "TN41AB1234"

    sample_pdf_b64 = base64.b64encode(b"%PDF-1.4 test").decode("utf-8")
    with patch(
        "app.services.vehicle_service.VehicleRepository.get_document",
        return_value=f"data:application/pdf;base64,{sample_pdf_b64}",
    ):
        pdf_res = client.get("/api/admin/vehicles/1/insurance-pdf", headers=admin_headers)
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content == b"%PDF-1.4 test"

    with (
        patch("app.services.vehicle_service.VehicleRepository.get_by_id", return_value={"id": 1}),
        patch("app.services.vehicle_service.VehicleExpenseRepository.create"),
    ):
        exp_res = client.post(
            "/api/admin/vehicle-expenses",
            headers=admin_headers,
            json={"vehicle_id": 1, "expense_date": "2026-12-31", "expense_amount": 1500},
        )
        assert exp_res.status_code == 200

    with patch("app.services.vehicle_service.VehicleExpenseRepository.delete_many", return_value=2):
        bulk_res = client.post(
            "/api/admin/vehicle-expenses/delete-selected",
            headers=admin_headers,
            json={"expense_ids": [1, 2, 2]},
        )
        assert bulk_res.status_code == 200
        assert "2 vehicle expenses" in bulk_res.json()["message"]


def test_coconut_daily_updates_profit_calculation(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    with (
        patch("app.services.coconut_service.CoconutRepository.exists_by_date", return_value=False),
        patch("app.services.coconut_service.CoconutRepository.create") as mock_create,
    ):
        res = client.post(
            "/api/admin/coconut-daily-updates",
            headers=admin_headers,
            json={
                "update_date": "2026-12-31",
                "coconut_amount": 10000,
                "daily_expense": 1500,
                "market_amount": 15000,
            },
        )
        assert res.status_code == 200
        mock_create.assert_called_once_with(
            update_date="2026-12-31",
            coconut_amount=10000.0,
            daily_expense=1500.0,
            market_amount=15000.0,
            day_profit=3500.0,
        )
