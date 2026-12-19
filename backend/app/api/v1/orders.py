"""Phase D FastAPI routes: Purchase Orders, Sales Orders, Amendments & Timeline."""

from fastapi import APIRouter, Depends
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.orders import (
    OrderAcceptRequest,
    OrderAmendmentCreate,
    OrderAmendmentRespond,
    OrderCancelRequest,
    OrderRejectRequest,
)
from app.services.orders import OrdersService

router = APIRouter(tags=["orders"])


@router.get("/purchase-orders")
def list_pos(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return OrdersService(supabase).list_pos(membership.organization_id)


@router.post("/purchase-orders/from-award/{award_id}", status_code=201)
def create_po_from_award(
    award_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).create_po_from_award(membership.organization_id, user.user_id, membership.role, award_id)


@router.get("/purchase-orders/{order_id}")
def get_po(
    order_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).get_po(membership.organization_id, order_id)


@router.post("/purchase-orders/{order_id}/issue")
def issue_po(
    order_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).issue_po(membership.organization_id, user.user_id, membership.role, order_id)


@router.post("/purchase-orders/{order_id}/cancel")
def cancel_po(
    order_id: str,
    payload: OrderCancelRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).cancel_po(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.get("/sales-orders")
def list_sos(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return OrdersService(supabase).list_sos(membership.organization_id)


@router.get("/sales-orders/{order_id}")
def get_so(
    order_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).get_so(membership.organization_id, order_id)


@router.post("/sales-orders/{order_id}/accept")
def accept_so(
    order_id: str,
    payload: OrderAcceptRequest = OrderAcceptRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).accept_so(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.post("/sales-orders/{order_id}/reject")
def reject_so(
    order_id: str,
    payload: OrderRejectRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).reject_so(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.post("/orders/{order_id}/amendments", status_code=201)
def create_amendment(
    order_id: str,
    payload: OrderAmendmentCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).request_amendment(membership.organization_id, user.user_id, membership.role, order_id, payload)


@router.get("/orders/{order_id}/amendments")
def list_amendments(
    order_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return OrdersService(supabase).list_amendments(membership.organization_id, order_id)


@router.post("/amendments/{amendment_id}/approve")
def approve_amendment(
    amendment_id: str,
    payload: OrderAmendmentRespond = OrderAmendmentRespond(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).respond_amendment(membership.organization_id, user.user_id, membership.role, amendment_id, True, payload)


@router.post("/amendments/{amendment_id}/reject")
def reject_amendment(
    amendment_id: str,
    payload: OrderAmendmentRespond = OrderAmendmentRespond(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return OrdersService(supabase).respond_amendment(membership.organization_id, user.user_id, membership.role, amendment_id, False, payload)


@router.get("/orders/{order_id}/timeline")
def get_order_timeline(
    order_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return OrdersService(supabase).get_timeline(membership.organization_id, order_id)
