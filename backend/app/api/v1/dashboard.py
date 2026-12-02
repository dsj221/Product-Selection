from fastapi import APIRouter, Request

from app.api.catalog_deps import CatalogSession, DatasetVersion
from app.services.catalog import CatalogNotFound
from app.services.dashboard import DashboardSummary, get_dashboard_summary, get_fixture_summary

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/dashboard/summary")
async def dashboard_summary(
    request: Request, session: CatalogSession, dataset_version: DatasetVersion = None
) -> DashboardSummary:
    if request.app.state.settings.data_mode == "fixture":
        summary = get_fixture_summary()
        if dataset_version not in (None, summary.dataset_version):
            raise CatalogNotFound
        return summary
    return await get_dashboard_summary(session, dataset_version)
