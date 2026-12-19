"""Transaction Chain API endpoints under /api/v1/chains."""

from typing import Literal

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
    ChainCreate,
    ChainResponse,
    ChainStatus,
    ChainUpdate,
    PaginatedChains,
)
from app.services.chains import ChainService

router = APIRouter(prefix="/chains", tags=["chains"])


@router.get("", response_model=PaginatedChains, summary="List transaction chains")
def list_chains(
    search: str | None = Query(default=None),
    status: ChainStatus | None = Query(default=None),
    counterparty_id: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    sort_by: Literal["created_at", "transaction_date"] = Query(default="created_at"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> PaginatedChains:
    service = ChainService(supabase)
    return service.list_chains(
        org_id=membership.organization_id,
        search=search,
        chain_status=status,
        counterparty_id=counterparty_id,
        include_archived=include_archived,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ChainResponse, status_code=201, summary="Create transaction chain")
def create_chain(
    payload: ChainCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ChainResponse:
    service = ChainService(supabase)
    return service.create_chain(membership.organization_id, user.user_id, payload)


@router.get("/{chain_id}", response_model=ChainResponse, summary="Get transaction chain details")
def get_chain(
    chain_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ChainResponse:
    service = ChainService(supabase)
    return service.get_chain(membership.organization_id, chain_id)


@router.patch("/{chain_id}", response_model=ChainResponse, summary="Update transaction chain")
def update_chain(
    chain_id: str,
    payload: ChainUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ChainResponse:
    service = ChainService(supabase)
    return service.update_chain(membership.organization_id, user.user_id, chain_id, payload)


@router.delete("/{chain_id}", response_model=ChainResponse, summary="Archive transaction chain")
def archive_chain(
    chain_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ChainResponse:
    service = ChainService(supabase)
    return service.archive_chain(membership.organization_id, user.user_id, chain_id)
