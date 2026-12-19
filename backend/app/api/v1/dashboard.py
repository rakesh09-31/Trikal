"""Dashboard summary API endpoint backed by real Supabase counts."""

from fastapi import APIRouter, Depends
from supabase import Client

from app.core.security import (
    OrganizationMembership,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.domain import DashboardSummaryResponse
from app.services.chains import ChainService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Real-time buyer and transaction summary counts",
)
def get_dashboard_summary(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> DashboardSummaryResponse:
    service = ChainService(supabase)
    return service.get_dashboard_summary(membership.organization_id)
