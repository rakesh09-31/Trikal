"""Phase F FastAPI routes: Dispatches, Shipments, Tracking, Delivery, POD & Goods Receipts."""

from fastapi import APIRouter, Depends
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.logistics import (
    DeliveryAttemptCreate,
    DeliveryCompleteRequest,
    DispatchCreate,
    GoodsReceiptCreate,
    ProofOfDeliveryCreate,
    ShipmentAssignRequest,
    ShipmentCreate,
    ShipmentEventCreate,
    ShipmentLocationCreate,
    ShipmentRejectRequest,
)
from app.services.logistics import LogisticsService

router = APIRouter(tags=["logistics"])


# ---------- Dispatches ----------
@router.get("/logistics/dispatches")
def list_dispatches(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return LogisticsService(supabase).list_dispatches(membership.organization_id)


@router.post("/logistics/dispatches", status_code=201)
def create_dispatch(
    payload: DispatchCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).create_dispatch(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/logistics/dispatches/{dispatch_id}")
def get_dispatch(
    dispatch_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).get_dispatch(membership.organization_id, dispatch_id)


@router.post("/logistics/dispatches/{dispatch_id}/pack")
def pack_dispatch(
    dispatch_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).pack_dispatch(membership.organization_id, user.user_id, membership.role, dispatch_id)


@router.post("/logistics/dispatches/{dispatch_id}/dispatch")
def send_dispatch(
    dispatch_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).dispatch_order(membership.organization_id, user.user_id, membership.role, dispatch_id)


# ---------- Shipments & Assignments ----------
@router.get("/logistics/shipments")
def list_shipments(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return LogisticsService(supabase).list_shipments(membership.organization_id)


@router.post("/logistics/shipments", status_code=201)
def create_shipment(
    payload: ShipmentCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).create_shipment(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/logistics/shipments/{shipment_id}")
def get_shipment(
    shipment_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).get_shipment(membership.organization_id, shipment_id)


@router.post("/logistics/shipments/{shipment_id}/assign")
def assign_shipment(
    shipment_id: str,
    payload: ShipmentAssignRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).assign_shipment(membership.organization_id, user.user_id, membership.role, shipment_id, payload)


@router.post("/logistics/shipments/{shipment_id}/accept")
def accept_shipment(
    shipment_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).accept_assignment(membership.organization_id, user.user_id, membership.role, shipment_id)


@router.post("/logistics/shipments/{shipment_id}/reject")
def reject_shipment(
    shipment_id: str,
    payload: ShipmentRejectRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).reject_assignment(membership.organization_id, user.user_id, membership.role, shipment_id, payload)


# ---------- Tracking & Delivery ----------
@router.get("/logistics/shipments/{shipment_id}/tracking")
def get_tracking(
    shipment_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).get_tracking(membership.organization_id, shipment_id)


@router.post("/logistics/shipments/{shipment_id}/events", status_code=201)
def add_tracking_event(
    shipment_id: str,
    payload: ShipmentEventCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).add_event(membership.organization_id, user.user_id, membership.role, shipment_id, payload)


@router.post("/logistics/shipments/{shipment_id}/locations", status_code=201)
def add_tracking_location(
    shipment_id: str,
    payload: ShipmentLocationCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).add_location(membership.organization_id, user.user_id, membership.role, shipment_id, payload)


@router.post("/logistics/shipments/{shipment_id}/delivery-attempts", status_code=201)
def add_delivery_attempt(
    shipment_id: str,
    payload: DeliveryAttemptCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).record_delivery_attempt(membership.organization_id, user.user_id, membership.role, shipment_id, payload)


@router.post("/logistics/shipments/{shipment_id}/deliver", status_code=201)
def deliver_shipment(
    shipment_id: str,
    payload: DeliveryCompleteRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).complete_delivery(membership.organization_id, user.user_id, membership.role, shipment_id, payload)


@router.post("/logistics/shipments/{shipment_id}/proof-of-delivery", status_code=201)
def add_pod(
    shipment_id: str,
    payload: ProofOfDeliveryCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).add_proof_of_delivery(membership.organization_id, user.user_id, membership.role, shipment_id, payload)


# ---------- Goods Receipts ----------
@router.get("/goods-receipts")
def list_goods_receipts(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return LogisticsService(supabase).list_goods_receipts(membership.organization_id)


@router.post("/goods-receipts", status_code=201)
def create_goods_receipt(
    payload: GoodsReceiptCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).create_goods_receipt(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/goods-receipts/{gr_id}")
def get_goods_receipt(
    gr_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).get_goods_receipt(membership.organization_id, gr_id)


@router.post("/goods-receipts/{gr_id}/confirm")
def confirm_goods_receipt(
    gr_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).confirm_goods_receipt(membership.organization_id, user.user_id, membership.role, gr_id)


@router.post("/goods-receipts/{gr_id}/reject")
def reject_goods_receipt(
    gr_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return LogisticsService(supabase).reject_goods_receipt(membership.organization_id, user.user_id, membership.role, gr_id)
