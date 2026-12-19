"""Phase H FastAPI routes: Invoices, GST, AR/AP, Payments, Allocations, Adjustments, Holds & Reminders."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.finance import (
    AdjustmentNoteCreate,
    CollectionActivityCreate,
    InvoiceCreate,
    InvoiceFromOrderRequest,
    PaymentAllocateRequest,
    PaymentCreate,
    PaymentHoldCreate,
    ReminderCreate,
)
from app.services.finance import FinanceService

router = APIRouter(tags=["finance"])


# ---------- Invoices ----------
@router.get("/finance/invoices")
def list_invoices(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return FinanceService(supabase).list_invoices(membership.organization_id)


@router.post("/finance/invoices", status_code=201)
def create_invoice(
    payload: InvoiceCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).create_invoice(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/finance/invoices/from-order", status_code=201)
def create_invoice_from_order(
    payload: InvoiceFromOrderRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).create_invoice_from_order(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/finance/invoices/{invoice_id}")
def get_invoice(
    invoice_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).get_invoice(membership.organization_id, invoice_id)


@router.post("/finance/invoices/{invoice_id}/approve")
def approve_invoice(
    invoice_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).approve_invoice(membership.organization_id, user.user_id, membership.role, invoice_id)


@router.post("/finance/invoices/{invoice_id}/reject")
def reject_invoice(
    invoice_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).reject_invoice(membership.organization_id, user.user_id, membership.role, invoice_id)


@router.post("/finance/invoices/{invoice_id}/holds", status_code=201)
def create_payment_hold(
    invoice_id: str,
    payload: PaymentHoldCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).create_payment_hold(membership.organization_id, user.user_id, membership.role, invoice_id, payload)


# ---------- AR & AP ----------
@router.get("/finance/receivables/summary")
def get_ar_summary(
    currency: str = Query(default="INR"),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).get_receivables_summary(membership.organization_id, currency)


@router.get("/finance/payables/summary")
def get_ap_summary(
    currency: str = Query(default="INR"),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).get_payables_summary(membership.organization_id, currency)


# ---------- Payments & Allocations ----------
@router.get("/finance/payments")
def list_payments(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return FinanceService(supabase).list_payments(membership.organization_id)


@router.post("/finance/payments", status_code=201)
def create_payment(
    payload: PaymentCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).create_payment(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/finance/payments/{payment_id}/verify")
def verify_payment(
    payment_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).verify_payment(membership.organization_id, user.user_id, membership.role, payment_id)


@router.post("/finance/payments/{payment_id}/reverse")
def reverse_payment(
    payment_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).reverse_payment(membership.organization_id, user.user_id, membership.role, payment_id)


@router.post("/finance/payments/{payment_id}/allocate", status_code=201)
def allocate_payment(
    payment_id: str,
    payload: PaymentAllocateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).allocate_payment(membership.organization_id, user.user_id, membership.role, payment_id, payload)


# ---------- Adjustments ----------
@router.get("/finance/adjustments")
def list_adjustments(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return FinanceService(supabase).list_adjustments(membership.organization_id)


@router.post("/finance/adjustments", status_code=201)
def create_adjustment(
    payload: AdjustmentNoteCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).create_adjustment(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/finance/adjustments/{note_id}/approve")
def approve_adjustment(
    note_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).approve_adjustment(membership.organization_id, user.user_id, membership.role, note_id)


# ---------- Reminders & Collections ----------
@router.get("/finance/reminders")
def list_reminders(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return FinanceService(supabase).list_reminders(membership.organization_id)


@router.post("/finance/reminders", status_code=201)
def create_reminder(
    payload: ReminderCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).create_reminder(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/finance/collection-activities", status_code=201)
def create_collection_activity(
    payload: CollectionActivityCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return FinanceService(supabase).create_collection_activity(membership.organization_id, user.user_id, membership.role, payload)
