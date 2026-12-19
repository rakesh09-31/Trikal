"""Buyer / Counterparty API endpoints under /api/v1/counterparties."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.domain import (
    CounterpartyCreate,
    CounterpartyResponse,
    CounterpartyUpdate,
    PaginatedCounterparties,
)
from app.services.counterparties import CounterpartyService

router = APIRouter(prefix="/counterparties", tags=["counterparties"])


@router.get("", response_model=PaginatedCounterparties, summary="List buyers for organization")
def list_counterparties(
    search: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    has_gstin: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> PaginatedCounterparties:
    service = CounterpartyService(supabase)
    return service.list_counterparties(
        org_id=membership.organization_id,
        search=search,
        include_archived=include_archived,
        has_gstin=has_gstin,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=CounterpartyResponse, status_code=201, summary="Create a buyer")
def create_counterparty(
    payload: CounterpartyCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> CounterpartyResponse:
    service = CounterpartyService(supabase)
    return service.create_counterparty(membership.organization_id, user.user_id, payload)


@router.get("/{buyer_id}", response_model=CounterpartyResponse, summary="Get buyer details")
def get_counterparty(
    buyer_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> CounterpartyResponse:
    service = CounterpartyService(supabase)
    return service.get_counterparty(membership.organization_id, buyer_id)


@router.patch("/{buyer_id}", response_model=CounterpartyResponse, summary="Update a buyer")
def update_counterparty(
    buyer_id: str,
    payload: CounterpartyUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> CounterpartyResponse:
    service = CounterpartyService(supabase)
    return service.update_counterparty(
        membership.organization_id, user.user_id, buyer_id, payload
    )


@router.delete("/{buyer_id}", summary="Delete buyer if no linked transactions exist")
def delete_counterparty(
    buyer_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    service = CounterpartyService(supabase)
    return service.delete_counterparty(membership.organization_id, user.user_id, buyer_id)
