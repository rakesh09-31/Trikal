"""Phase G FastAPI routes: Quality Plans, Inspections, NCRs, Quarantine, CAPA, Disputes & Analytics."""

from fastapi import APIRouter, Depends
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.quality import (
    CapaCreate,
    CapaVerifyRequest,
    DisputeCreate,
    DisputeProposalCreate,
    DisputeResolveRequest,
    DisputeResponseCreate,
    InspectionCreate,
    InspectionDecisionRequest,
    NcrAssignRequest,
    NcrCreate,
    NcrUpdate,
    QualityPlanCreate,
    QualityPlanVersionCreate,
    QuarantineActionRequest,
    QuarantineCreate,
)
from app.services.quality import QualityService

router = APIRouter(tags=["quality"])


# ---------- Dashboard ----------
@router.get("/quality/dashboard")
def get_quality_dashboard(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).get_dashboard(membership.organization_id)


# ---------- Quality Plans ----------
@router.get("/quality/plans")
def list_plans(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return QualityService(supabase).list_plans(membership.organization_id)


@router.post("/quality/plans", status_code=201)
def create_plan(
    payload: QualityPlanCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).create_plan(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/quality/plans/{plan_id}")
def get_plan(
    plan_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).get_plan(membership.organization_id, plan_id)


@router.post("/quality/plans/{plan_id}/versions", status_code=201)
def add_plan_version(
    plan_id: str,
    payload: QualityPlanVersionCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).add_plan_version(membership.organization_id, user.user_id, membership.role, plan_id, payload)


# ---------- Inspections ----------
@router.get("/quality/inspections")
def list_inspections(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return QualityService(supabase).list_inspections(membership.organization_id)


@router.post("/quality/inspections", status_code=201)
def create_inspection(
    payload: InspectionCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).create_inspection(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/quality/inspections/{insp_id}")
def get_inspection(
    insp_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).get_inspection(membership.organization_id, insp_id)


@router.post("/quality/inspections/{insp_id}/submit")
def submit_inspection(
    insp_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).submit_inspection(membership.organization_id, user.user_id, membership.role, insp_id)


@router.post("/quality/inspections/{insp_id}/approve")
def approve_inspection(
    insp_id: str,
    payload: InspectionDecisionRequest = InspectionDecisionRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).approve_inspection(membership.organization_id, user.user_id, membership.role, insp_id, payload)


@router.post("/quality/inspections/{insp_id}/reject")
def reject_inspection(
    insp_id: str,
    payload: InspectionDecisionRequest = InspectionDecisionRequest(decision="failed"),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).reject_inspection(membership.organization_id, user.user_id, membership.role, insp_id, payload)


# ---------- NCR ----------
@router.get("/quality/ncrs")
def list_ncrs(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return QualityService(supabase).list_ncrs(membership.organization_id)


@router.post("/quality/ncrs", status_code=201)
def create_ncr(
    payload: NcrCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).create_ncr(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/quality/ncrs/{ncr_id}")
def get_ncr(
    ncr_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).get_ncr(membership.organization_id, ncr_id)


@router.patch("/quality/ncrs/{ncr_id}")
def update_ncr(
    ncr_id: str,
    payload: NcrUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).update_ncr(membership.organization_id, user.user_id, membership.role, ncr_id, payload)


@router.post("/quality/ncrs/{ncr_id}/assign")
def assign_ncr(
    ncr_id: str,
    payload: NcrAssignRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).assign_ncr(membership.organization_id, user.user_id, membership.role, ncr_id, payload)


@router.post("/quality/ncrs/{ncr_id}/close")
def close_ncr(
    ncr_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).close_ncr(membership.organization_id, user.user_id, membership.role, ncr_id)


@router.post("/quality/ncrs/{ncr_id}/reopen")
def reopen_ncr(
    ncr_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).reopen_ncr(membership.organization_id, user.user_id, membership.role, ncr_id)


# ---------- Quarantines ----------
@router.get("/quality/quarantines")
def list_quarantines(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return QualityService(supabase).list_quarantines(membership.organization_id)


@router.post("/quality/quarantines", status_code=201)
def create_quarantine(
    payload: QuarantineCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).create_quarantine(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/quality/quarantines/{q_id}/release")
def release_quarantine(
    q_id: str,
    payload: QuarantineActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).release_quarantine(membership.organization_id, user.user_id, membership.role, q_id, payload)


@router.post("/quality/quarantines/{q_id}/approve-rework")
def rework_quarantine(
    q_id: str,
    payload: QuarantineActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).mark_quarantine_disposition(membership.organization_id, user.user_id, membership.role, q_id, "approved_for_rework", payload)


@router.post("/quality/quarantines/{q_id}/approve-return")
def return_quarantine(
    q_id: str,
    payload: QuarantineActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).mark_quarantine_disposition(membership.organization_id, user.user_id, membership.role, q_id, "approved_for_return", payload)


# ---------- CAPA ----------
@router.get("/quality/capas")
def list_capas(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return QualityService(supabase).list_capas(membership.organization_id)


@router.post("/quality/capas", status_code=201)
def create_capa(
    payload: CapaCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).create_capa(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/quality/capas/{capa_id}/verify")
def verify_capa(
    capa_id: str,
    payload: CapaVerifyRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).verify_capa(membership.organization_id, user.user_id, membership.role, capa_id, payload)


@router.post("/quality/capas/{capa_id}/close")
def close_capa(
    capa_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).close_capa(membership.organization_id, user.user_id, membership.role, capa_id)


# ---------- Disputes ----------
@router.get("/quality/disputes")
def list_disputes(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return QualityService(supabase).list_disputes(membership.organization_id)


@router.post("/quality/disputes", status_code=201)
def create_dispute(
    payload: DisputeCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).create_dispute(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/quality/disputes/{dispute_id}")
def get_dispute(
    dispute_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).get_dispute(membership.organization_id, dispute_id)


@router.post("/quality/disputes/{dispute_id}/responses", status_code=201)
def add_dispute_response(
    dispute_id: str,
    payload: DisputeResponseCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).add_dispute_response(membership.organization_id, user.user_id, membership.role, dispute_id, payload)


@router.post("/quality/disputes/{dispute_id}/proposals", status_code=201)
def add_dispute_proposal(
    dispute_id: str,
    payload: DisputeProposalCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).add_dispute_proposal(membership.organization_id, user.user_id, membership.role, dispute_id, payload)


@router.post("/quality/disputes/{dispute_id}/resolve")
def resolve_dispute(
    dispute_id: str,
    payload: DisputeResolveRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).resolve_dispute(membership.organization_id, user.user_id, membership.role, dispute_id, payload)


@router.post("/quality/disputes/{dispute_id}/escalate")
def escalate_dispute(
    dispute_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).escalate_dispute(membership.organization_id, user.user_id, membership.role, dispute_id)


# ---------- Analytics ----------
@router.get("/quality/suppliers/{supplier_id}/scorecard")
def get_supplier_scorecard(
    supplier_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).get_supplier_scorecard(membership.organization_id, supplier_id)


@router.get("/quality/traceability/{batch_id}")
def get_batch_traceability(
    batch_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return QualityService(supabase).get_batch_traceability(membership.organization_id, batch_id)
