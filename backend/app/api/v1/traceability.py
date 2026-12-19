"""Phase K FastAPI routes: Canonical Evidence Nodes, Relationships, Completeness, Timeline, Integrity & Passport Snapshots."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.traceability import (
    EvidenceNodeCreate,
    EvidenceRelationshipCreate,
    EvidenceRelationshipReview,
    EvidenceWaiverCreate,
    IntegrityVerifyRequest,
)
from app.services.traceability import TraceabilityService

router = APIRouter(tags=["traceability"])


@router.get("/traceability/nodes")
def list_nodes(
    chain_id: str | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return TraceabilityService(supabase).list_nodes(membership.organization_id, chain_id)


@router.post("/traceability/nodes", status_code=201)
def register_node(
    payload: EvidenceNodeCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).register_node(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/traceability/relationships")
def list_relationships(
    chain_id: str | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return TraceabilityService(supabase).list_relationships(membership.organization_id, chain_id)


@router.post("/traceability/relationships", status_code=201)
def create_relationship(
    payload: EvidenceRelationshipCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).create_relationship(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/traceability/relationships/{rel_id}/review")
def review_relationship(
    rel_id: str,
    payload: EvidenceRelationshipReview,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).review_relationship(membership.organization_id, user.user_id, membership.role, rel_id, payload)


@router.get("/traceability/chains/{chain_id}/completeness")
def get_completeness(
    chain_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).get_completeness(membership.organization_id, chain_id)


@router.post("/traceability/chains/{chain_id}/waivers", status_code=201)
def add_waiver(
    chain_id: str,
    payload: EvidenceWaiverCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).add_waiver(membership.organization_id, user.user_id, membership.role, chain_id, payload)


@router.get("/traceability/chains/{chain_id}/timeline")
def get_timeline(
    chain_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return TraceabilityService(supabase).get_timeline(membership.organization_id, chain_id)


@router.post("/traceability/integrity/verify")
def verify_integrity(
    payload: IntegrityVerifyRequest,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).verify_integrity(payload)


@router.post("/traceability/chains/{chain_id}/passports", status_code=201)
def generate_passport_snapshot(
    chain_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).generate_passport_snapshot(membership.organization_id, user.user_id, membership.role, chain_id)


@router.get("/traceability/chains/{chain_id}/passports")
def list_passport_snapshots(
    chain_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return TraceabilityService(supabase).list_passport_snapshots(membership.organization_id, chain_id)


@router.get("/traceability/passports/compare")
def compare_snapshots(
    a: str = Query(...),
    b: str = Query(...),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return TraceabilityService(supabase).compare_snapshots(membership.organization_id, a, b)
