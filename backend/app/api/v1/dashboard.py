from fastapi import APIRouter, Request

from app.services.dashboard import DashboardSummary, get_dashboard_summary

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/dashboard/summary")
def dashboard_summary(request: Request) -> DashboardSummary:
    return get_dashboard_summary(request.app.state.settings.data_mode)
