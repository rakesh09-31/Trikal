"""Phase C FastAPI routes: Requirements, RFQs, Quotations, Comparison, Negotiation & Award."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.procurement import (
    AwardRequest,
    NegotiationCreateRequest,
    NegotiationRespondRequest,
    QuotationCreate,
    QuotationReviseRequest,
    RequirementCreate,
    RequirementUpdate,
    RfqComparisonResponse,
    RfqCreate,
    RfqInviteRequest,
)
from app.services.procurement import ProcurementService

router = APIRouter(tags=["procurement"])


@router.get("/requirements")
def list_requirements(
    mine_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProcurementService(supabase).list_requirements(membership.organization_id, mine_only, search)


@router.post("/requirements", status_code=201)
def create_requirement(
    payload: RequirementCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).create_requirement(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/requirements/{requirement_id}")
def get_requirement(
    requirement_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).get_requirement(membership.organization_id, requirement_id)


@router.patch("/requirements/{requirement_id}")
def update_requirement(
    requirement_id: str,
    payload: RequirementUpdate,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).update_requirement(membership.organization_id, membership.role, requirement_id, payload)


@router.post("/requirements/{requirement_id}/publish")
def publish_requirement(
    requirement_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).set_requirement_status(membership.organization_id, membership.role, requirement_id, "published")


@router.post("/requirements/{requirement_id}/close")
def close_requirement(
    requirement_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).set_requirement_status(membership.organization_id, membership.role, requirement_id, "closed")


@router.get("/rfqs")
def list_rfqs(
    mine_only: bool = Query(default=False),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProcurementService(supabase).list_rfqs(membership.organization_id, mine_only)


@router.post("/rfqs", status_code=201)
def create_rfq(
    payload: RfqCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).create_rfq(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/rfqs/{rfq_id}")
def get_rfq(
    rfq_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).get_rfq(membership.organization_id, rfq_id)


@router.post("/rfqs/{rfq_id}/publish")
def publish_rfq(
    rfq_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).publish_rfq(membership.organization_id, user.user_id, membership.role, rfq_id)


@router.post("/rfqs/{rfq_id}/invite")
def invite_suppliers(
    rfq_id: str,
    payload: RfqInviteRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProcurementService(supabase).invite_suppliers(membership.organization_id, user.user_id, membership.role, rfq_id, payload.supplier_org_ids)


@router.get("/rfqs/{rfq_id}/invitations")
def list_invitations(
    rfq_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProcurementService(supabase).list_invitations(membership.organization_id, rfq_id)


@router.get("/quotations")
def list_quotations(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProcurementService(supabase).list_quotations(membership.organization_id)


@router.post("/rfqs/{rfq_id}/quotations", status_code=201)
def create_quotation(
    rfq_id: str,
    payload: QuotationCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).create_quotation(membership.organization_id, user.user_id, membership.role, rfq_id, payload)


@router.get("/quotations/{quotation_id}")
def get_quotation(
    quotation_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).get_quotation(membership.organization_id, quotation_id)


@router.post("/quotations/{quotation_id}/submit")
def submit_quotation(
    quotation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).submit_or_withdraw(membership.organization_id, user.user_id, membership.role, quotation_id, "submitted")


@router.post("/quotations/{quotation_id}/withdraw")
def withdraw_quotation(
    quotation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).submit_or_withdraw(membership.organization_id, user.user_id, membership.role, quotation_id, "withdrawn")


@router.post("/quotations/{quotation_id}/revise")
def revise_quotation(
    quotation_id: str,
    payload: QuotationReviseRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).revise_quotation(membership.organization_id, user.user_id, membership.role, quotation_id, payload)


@router.get("/rfqs/{rfq_id}/comparison", response_model=RfqComparisonResponse)
def compare_rfq(
    rfq_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> RfqComparisonResponse:
    return ProcurementService(supabase).compare_rfq_quotations(membership.organization_id, rfq_id)


@router.post("/quotations/{quotation_id}/negotiations", status_code=201)
def create_negotiation(
    quotation_id: str,
    payload: NegotiationCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).create_negotiation(membership.organization_id, user.user_id, membership.role, quotation_id, payload)


@router.get("/quotations/{quotation_id}/negotiations")
def list_negotiations(
    quotation_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProcurementService(supabase).list_negotiations(membership.organization_id, quotation_id)


@router.post("/negotiations/{negotiation_id}/respond")
def respond_negotiation(
    negotiation_id: str,
    payload: NegotiationRespondRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).respond_negotiation(membership.organization_id, user.user_id, membership.role, negotiation_id, payload)


@router.post("/quotations/{quotation_id}/shortlist")
def shortlist_quotation(
    quotation_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).set_shortlist(membership.organization_id, membership.role, quotation_id, True)


@router.delete("/quotations/{quotation_id}/shortlist")
def unshortlist_quotation(
    quotation_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).set_shortlist(membership.organization_id, membership.role, quotation_id, False)


@router.post("/rfqs/{rfq_id}/award", status_code=201)
def award_rfq(
    rfq_id: str,
    payload: AwardRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProcurementService(supabase).award_rfq(membership.organization_id, user.user_id, membership.role, rfq_id, payload)
