"""Admin report business logic service."""

from app.repositories.report_repository import ReportRepository
from app.schemas.report import AdminReportResponse


class ReportService:
    """Business logic for dashboard reporting."""

    @staticmethod
    def get_admin_reports() -> AdminReportResponse:
        summary = ReportRepository.get_admin_summary()
        return AdminReportResponse(**summary)
