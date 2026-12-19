"""Evidence Graph & Deterministic Reconciliation API routes under /api/v1."""

from fastapi import APIRouter, Depends
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.reconciliation import (
    DiscrepancyResponse,
    DiscrepancyUpdate,
    EvidenceGraphResponse,
    EvidenceLinkCreate,
    EvidenceLinkResponse,
    EvidenceLinkUpdate,
    ReconciliationResponse,
)
from app.services.graph_reconciliation_service import GraphReconciliationService

router = APIRouter(tags=["reconciliation"])


@router.get(
    "/chains/{chain_id}/evidence-graph",
    response_model=EvidenceGraphResponse,
    summary="Fetch transaction evidence graph nodes and links",
)
def get_evidence_graph(
    chain_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> EvidenceGraphResponse:
    return GraphReconciliationService(supabase).get_evidence_graph(
        membership.organization_id, chain_id
    )


@router.post(
    "/chains/{chain_id}/evidence-links",
    response_model=EvidenceLinkResponse,
    status_code=201,
    summary="Create a manual evidence link between two documents",
)
def create_evidence_link(
    chain_id: str,
    payload: EvidenceLinkCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> EvidenceLinkResponse:
    return GraphReconciliationService(supabase).create_evidence_link(
        membership.organization_id, user.user_id, chain_id, payload
    )


@router.patch(
    "/evidence-links/{link_id}",
    response_model=EvidenceLinkResponse,
    summary="Confirm or reject a suggested evidence link",
)
def update_evidence_link(
    link_id: str,
    payload: EvidenceLinkUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> EvidenceLinkResponse:
    return GraphReconciliationService(supabase).update_evidence_link(
        membership.organization_id, user.user_id, link_id, payload
    )


@router.delete(
    "/evidence-links/{link_id}",
    summary="Remove an evidence link",
)
def delete_evidence_link(
    link_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return GraphReconciliationService(supabase).delete_evidence_link(
        membership.organization_id, user.user_id, link_id
    )


@router.post(
    "/chains/{chain_id}/match-documents",
    response_model=list[EvidenceLinkResponse],
    summary="Run deterministic document matcher and persist suggested links",
)
def match_documents(
    chain_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[EvidenceLinkResponse]:
    return GraphReconciliationService(supabase).match_documents(
        membership.organization_id, user.user_id, chain_id
    )


@router.post(
    "/chains/{chain_id}/reconcile",
    response_model=ReconciliationResponse,
    summary="Run deterministic 5-way reconciliation engine",
)
def reconcile_chain(
    chain_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ReconciliationResponse:
    return GraphReconciliationService(supabase).reconcile_chain(
        membership.organization_id, user.user_id, chain_id
    )


@router.get(
    "/chains/{chain_id}/reconciliation",
    response_model=ReconciliationResponse,
    summary="Get latest reconciliation result and discrepancies",
)
def get_reconciliation(
    chain_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ReconciliationResponse:
    return GraphReconciliationService(supabase).get_latest_reconciliation(
        membership.organization_id, chain_id
    )


@router.patch(
    "/discrepancies/{discrepancy_id}",
    response_model=DiscrepancyResponse,
    summary="Review or resolve a discrepancy with explanation",
)
def update_discrepancy(
    discrepancy_id: str,
    payload: DiscrepancyUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> DiscrepancyResponse:
    return GraphReconciliationService(supabase).update_discrepancy(
        membership.organization_id, user.user_id, discrepancy_id, payload
    )
