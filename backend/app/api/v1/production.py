"""Phase E FastAPI routes: Production Orders, BOMs, MRP, Stages, Batches, QC Handoff & Procurement."""

from fastapi import APIRouter, Depends
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.production import (
    BomCreate,
    BomVersionCreate,
    MaterialStockActionRequest,
    ProcurementRejectRequest,
    ProcurementRequestCreate,
    ProductionBatchCreate,
    ProductionCompleteRequest,
    ProductionHoldRequest,
    ProductionOrderCreate,
    ProductionScheduleRequest,
    ProductionStageCreate,
    ProductionStageUpdate,
    QualityHandoffCreate,
)
from app.services.production import ProductionService

router = APIRouter(tags=["production"])


# ---------- Dashboard & Production Orders ----------
@router.get("/production/summary")
def get_production_summary(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).get_dashboard_summary(membership.organization_id)


@router.get("/production/orders")
def list_production_orders(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProductionService(supabase).list_orders(membership.organization_id)


@router.post("/production/orders", status_code=201)
def create_production_order(
    payload: ProductionOrderCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).create_order(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/production/orders/{order_id}")
def get_production_order(
    order_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).get_order(membership.organization_id, order_id)


@router.post("/production/orders/{order_id}/schedule")
def schedule_production_order(
    order_id: str,
    payload: ProductionScheduleRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).schedule_order(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.post("/production/orders/{order_id}/start")
def start_production_order(
    order_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).start_order(membership.organization_id, user.user_id, membership.role, order_id)


@router.post("/production/orders/{order_id}/complete")
def complete_production_order(
    order_id: str,
    payload: ProductionCompleteRequest = ProductionCompleteRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).complete_order(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.post("/production/orders/{order_id}/hold")
def hold_production_order(
    order_id: str,
    payload: ProductionHoldRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).hold_order(membership.organization_id, user.user_id, membership.role, order_id, payload)


# ---------- Bills of Materials ----------
@router.get("/production/boms")
def list_boms(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProductionService(supabase).list_boms(membership.organization_id)


@router.post("/production/boms", status_code=201)
def create_bom(
    payload: BomCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).create_bom(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/production/boms/{bom_id}")
def get_bom(
    bom_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).get_bom(membership.organization_id, bom_id)


@router.post("/production/boms/{bom_id}/versions", status_code=201)
def add_bom_version(
    bom_id: str,
    payload: BomVersionCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).add_bom_version(membership.organization_id, user.user_id, membership.role, bom_id, payload)


# ---------- Material Requirements & Stock Actions ----------
@router.get("/production/orders/{order_id}/materials")
def get_order_materials(
    order_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProductionService(supabase).get_materials(membership.organization_id, order_id)


@router.post("/production/orders/{order_id}/materials/reserve")
def reserve_order_material(
    order_id: str,
    payload: MaterialStockActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).reserve_material(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.post("/production/orders/{order_id}/materials/release")
def release_order_material(
    order_id: str,
    payload: MaterialStockActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).release_material(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.post("/production/orders/{order_id}/materials/consume")
def consume_order_material(
    order_id: str,
    payload: MaterialStockActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).consume_material(membership.organization_id, user.user_id, membership.role, order_id, payload)


# ---------- Stages, Batches & Quality Handoff ----------
@router.get("/production/orders/{order_id}/stages")
def list_order_stages(
    order_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProductionService(supabase).list_stages(membership.organization_id, order_id)


@router.post("/production/orders/{order_id}/stages", status_code=201)
def create_order_stage(
    order_id: str,
    payload: ProductionStageCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).create_stage(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.patch("/production/stages/{stage_id}")
def update_production_stage(
    stage_id: str,
    payload: ProductionStageUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).update_stage(membership.organization_id, user.user_id, membership.role, stage_id, payload)


@router.get("/production/batches")
def list_production_batches(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProductionService(supabase).list_batches(membership.organization_id)


@router.post("/production/batches", status_code=201)
def create_production_batch(
    payload: ProductionBatchCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).create_batch(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/production/orders/{order_id}/quality-handoff", status_code=201)
def create_quality_handoff(
    order_id: str,
    payload: QualityHandoffCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).create_quality_handoff(membership.organization_id, user.user_id, membership.role, order_id, payload)


# ---------- Internal Procurement Requests ----------
@router.get("/procurement/requests")
def list_procurement_requests(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return ProductionService(supabase).list_procurement_requests(membership.organization_id)


@router.post("/procurement/requests", status_code=201)
def create_procurement_request(
    payload: ProcurementRequestCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).create_procurement_request(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/procurement/requests/{req_id}")
def get_procurement_request(
    req_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).get_procurement_request(membership.organization_id, req_id)


@router.post("/procurement/requests/{req_id}/submit")
def submit_procurement_request(
    req_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).submit_procurement_request(membership.organization_id, user.user_id, membership.role, req_id)


@router.post("/procurement/requests/{req_id}/approve")
def approve_procurement_request(
    req_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).approve_procurement_request(membership.organization_id, user.user_id, membership.role, req_id)


@router.post("/procurement/requests/{req_id}/reject")
def reject_procurement_request(
    req_id: str,
    payload: ProcurementRejectRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return ProductionService(supabase).reject_procurement_request(membership.organization_id, user.user_id, membership.role, req_id, payload)
