"""Phase A API endpoints: Business Profiles, Team Roles, and B2B Industry Network."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.network import (
    BusinessProfileResponse,
    BusinessProfileUpsert,
    ConnectionCreateRequest,
    ConnectionResponse,
    ConnectionUpdateRequest,
    IndustryItem,
    InvitationItem,
    InviteMemberRequest,
    PublicBusinessCard,
    ReportOrganizationRequest,
    TeamMemberItem,
    TeamOverviewResponse,
    UpdateMemberRoleRequest,
)
from app.services.network import NetworkAndProfileService

router = APIRouter(tags=["network"])


@router.get("/organization/profile", response_model=BusinessProfileResponse)
def get_organization_profile(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> BusinessProfileResponse:
    return NetworkAndProfileService(supabase).get_profile(
        membership.organization_id, membership.organization_name
    )


@router.put("/organization/profile", response_model=BusinessProfileResponse)
def upsert_organization_profile(
    payload: BusinessProfileUpsert,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> BusinessProfileResponse:
    return NetworkAndProfileService(supabase).upsert_profile(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.get("/organization/members", response_model=TeamOverviewResponse)
def get_organization_team(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> TeamOverviewResponse:
    return NetworkAndProfileService(supabase).get_team(membership.organization_id)


@router.post("/organization/members/invite", response_model=InvitationItem, status_code=201)
def invite_team_member(
    payload: InviteMemberRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> InvitationItem:
    return NetworkAndProfileService(supabase).invite_member(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.patch("/organization/members/{member_id}", response_model=TeamMemberItem)
def update_member_role(
    member_id: str,
    payload: UpdateMemberRoleRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> TeamMemberItem:
    return NetworkAndProfileService(supabase).update_member_role(
        membership.organization_id, user.user_id, membership.role, member_id, payload.role
    )


@router.delete("/organization/members/{member_id}")
def remove_team_member(
    member_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return NetworkAndProfileService(supabase).remove_member(
        membership.organization_id, user.user_id, membership.role, member_id
    )


@router.get("/network/industries", response_model=list[IndustryItem])
def list_industries(
    _membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[IndustryItem]:
    return NetworkAndProfileService(supabase).list_industries()


@router.get("/network/businesses", response_model=list[PublicBusinessCard])
def discover_businesses(
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    business_role: str | None = Query(default=None),
    state: str | None = Query(default=None),
    city: str | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[PublicBusinessCard]:
    return NetworkAndProfileService(supabase).discover_businesses(
        org_id=membership.organization_id,
        search=search,
        industry=industry,
        business_role=business_role,
        state=state,
        city=city,
    )


@router.get("/network/connections", response_model=list[ConnectionResponse])
def list_connections(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[ConnectionResponse]:
    return NetworkAndProfileService(supabase).list_connections(membership.organization_id)


@router.post("/network/connections", response_model=ConnectionResponse, status_code=201)
def send_connection_request(
    payload: ConnectionCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ConnectionResponse:
    return NetworkAndProfileService(supabase).send_connection(
        membership.organization_id, user.user_id, payload
    )


@router.patch("/network/connections/{connection_id}", response_model=ConnectionResponse)
def update_connection(
    connection_id: str,
    payload: ConnectionUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ConnectionResponse:
    return NetworkAndProfileService(supabase).update_connection(
        membership.organization_id, user.user_id, connection_id, payload
    )


@router.delete("/network/connections/{connection_id}")
def delete_connection(
    connection_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return NetworkAndProfileService(supabase).delete_connection(
        membership.organization_id, user.user_id, connection_id
    )


@router.post("/network/reports", status_code=201)
def report_organization(
    payload: ReportOrganizationRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return NetworkAndProfileService(supabase).report_organization(
        membership.organization_id, user.user_id, payload
    )
