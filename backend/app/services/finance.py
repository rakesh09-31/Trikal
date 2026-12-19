"""Decimal-safe service layer for Phase H: Invoicing, GST, AR/AP, Payments, Allocations, Adjustments & Holds."""

from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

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

logger = logging.getLogger("tracex.finance")

FINANCE_APPROVER_ROLES = {"owner", "admin", "finance_manager", "accounts_manager"}
TWOPLACES = Decimal("0.01")


def _d(val: Any) -> Decimal:
    if val is None:
        return Decimal("0.00")
    return Decimal(str(val)).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def _f(val: Decimal) -> float:
    return float(val.quantize(TWOPLACES, rounding=ROUND_HALF_UP))


def _today() -> date:
    return date.today()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot modify financial records.")


def _check_finance_approver(role: str) -> None:
    if role not in FINANCE_APPROVER_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Finance approver role required for this action.")


def _aging_bucket(due_date_str: str | None, outstanding: Decimal) -> str:
    if outstanding <= Decimal("0.00"):
        return "settled"
    if not due_date_str:
        return "due_date_unknown"
    due = date.fromisoformat(due_date_str[:10])
    days = (_today() - due).days
    if days <= 0:
        return "not_due"
    if days <= 30:
        return "1_30_days"
    if days <= 60:
        return "31_60_days"
    if days <= 90:
        return "61_90_days"
    return "above_90_days"


class FinanceService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _get_invoice_raw(self, invoice_id: str) -> dict[str, Any]:
        res = self._supabase.table("financial_invoices").select("*").eq("id", invoice_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
        return res.data[0]

    def _invoice_financials(self, inv: dict[str, Any]) -> dict[str, Any]:
        inv_id = str(inv["id"])
        total = _d(inv.get("total_amount"))

        # Sum ONLY verified direct payments and verified allocations (avoid double-counting)
        verified_paid = Decimal("0.00")
        payments = (self._supabase.table("financial_payments").select("*").execute()).data or []
        pay_by_id = {str(p["id"]): p for p in payments}

        allocs = (
            self._supabase.table("financial_payment_allocations").select("*").eq("invoice_id", inv_id).execute()
        ).data or []
        alloc_pay_ids: set[str] = set()
        for a in allocs:
            p = pay_by_id.get(str(a["payment_id"]))
            if p and p.get("status") == "verified":
                verified_paid += _d(a.get("allocated_amount"))
                alloc_pay_ids.add(str(a["payment_id"]))

        for p in payments:
            if str(p.get("invoice_id") or "") == inv_id and p.get("status") == "verified" and str(p["id"]) not in alloc_pay_ids:
                verified_paid += _d(p.get("amount"))

        # Active dispute payment holds (never mutate original invoice total)
        holds = (
            self._supabase.table("financial_payment_holds")
            .select("*")
            .eq("invoice_id", inv_id)
            .eq("status", "active")
            .execute()
        ).data or []
        disputed_amt = sum((_d(h.get("disputed_amount")) for h in holds), Decimal("0.00"))
        outstanding = max(Decimal("0.00"), total - verified_paid)
        undisputed_amt = max(Decimal("0.00"), outstanding - disputed_amt)

        # Payment status derivation
        due_str = inv.get("due_date")
        if verified_paid >= total and total > Decimal("0.00"):
            pay_status = "paid"
        elif verified_paid > Decimal("0.00"):
            pay_status = "partially_paid"
        elif due_str and date.fromisoformat(str(due_str)[:10]) < _today():
            pay_status = "overdue"
        elif not due_str:
            pay_status = "due_date_unknown"
        else:
            pay_status = "unpaid"

        return {
            "verified_paid": _f(verified_paid),
            "outstanding_amount": _f(outstanding),
            "disputed_amount": _f(disputed_amt),
            "undisputed_amount": _f(undisputed_amt),
            "payment_status": pay_status,
            "aging_bucket": _aging_bucket(due_str, outstanding),
            "active_holds": holds,
        }

    # ---------- Invoices ----------
    def list_invoices(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("financial_invoices").select("*").execute()).data or []
        mine = [r for r in rows if org_id in {str(r["seller_org_id"]), str(r["buyer_org_id"])}]
        mine.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return [{**r, **self._invoice_financials(r)} for r in mine]

    def create_invoice(self, org_id: str, actor_id: str, role: str, payload: InvoiceCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        seller_existing = (
            self._supabase.table("financial_invoices").select("id, invoice_number").eq("seller_org_id", org_id).execute()
        ).data or []
        inv_num = (payload.invoice_number or f"INV-{len(seller_existing) + 1:04d}").strip()
        if any(str(r.get("invoice_number")).lower() == inv_num.lower() for r in seller_existing):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Invoice number '{inv_num}' already exists.")

        subtotal = Decimal("0.00")
        discount_total = Decimal("0.00")
        tax_total = Decimal("0.00")
        computed_items: list[dict[str, Any]] = []

        for it in payload.items:
            line_sub = _d(Decimal(str(it.quantity)) * Decimal(str(it.unit_price)))
            line_disc = _d(it.discount_amount)
            line_taxable = max(Decimal("0.00"), line_sub - line_disc)
            line_tax = _d(line_taxable * (Decimal(str(it.tax_rate)) / Decimal("100")))
            line_total = line_taxable + line_tax
            subtotal += line_sub
            discount_total += line_disc
            tax_total += line_tax
            computed_items.append(
                {
                    "product_id": it.product_id,
                    "description": it.description,
                    "hsn_sac_code": it.hsn_sac_code,
                    "quantity": float(it.quantity),
                    "unit": it.unit,
                    "unit_price": _f(_d(it.unit_price)),
                    "discount_amount": _f(line_disc),
                    "tax_rate": float(it.tax_rate),
                    "tax_amount": _f(line_tax),
                    "line_total": _f(line_total),
                }
            )

        taxable = max(Decimal("0.00"), subtotal - discount_total)
        if payload.is_interstate:
            cgst, sgst, igst = Decimal("0.00"), Decimal("0.00"), tax_total
        else:
            half = (tax_total / Decimal("2")).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
            cgst, sgst, igst = half, tax_total - half, Decimal("0.00")

        cess = _d(payload.cess_amount)
        shipping = _d(payload.shipping_charges)
        other = _d(payload.other_charges)
        total = taxable + tax_total + cess + shipping + other

        inv = (
            self._supabase.table("financial_invoices")
            .insert(
                {
                    "invoice_number": inv_num,
                    "invoice_type": payload.invoice_type,
                    "seller_org_id": org_id,
                    "buyer_org_id": payload.buyer_org_id,
                    "purchase_order_id": payload.purchase_order_id,
                    "sales_order_id": payload.sales_order_id,
                    "shipment_id": payload.shipment_id,
                    "goods_receipt_id": payload.goods_receipt_id,
                    "invoice_date": payload.invoice_date or _today().isoformat(),
                    "due_date": payload.due_date,
                    "currency": payload.currency.upper(),
                    "supplier_gstin": payload.supplier_gstin,
                    "buyer_gstin": payload.buyer_gstin,
                    "place_of_supply": payload.place_of_supply,
                    "subtotal": _f(subtotal),
                    "discount_amount": _f(discount_total),
                    "taxable_amount": _f(taxable),
                    "cgst_amount": _f(cgst),
                    "sgst_amount": _f(sgst),
                    "igst_amount": _f(igst),
                    "cess_amount": _f(cess),
                    "tax_amount": _f(tax_total),
                    "shipping_charges": _f(shipping),
                    "other_charges": _f(other),
                    "total_amount": _f(total),
                    "payment_terms": payload.payment_terms,
                    "notes": payload.notes,
                    "status": "draft",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        iid = str(inv["id"])
        for ci in computed_items:
            self._supabase.table("financial_invoice_items").insert({"invoice_id": iid, **ci}).execute()
        return self.get_invoice(org_id, iid)

    def create_invoice_from_order(
        self, org_id: str, actor_id: str, role: str, payload: InvoiceFromOrderRequest
    ) -> dict[str, Any]:
        po_res = self._supabase.table("purchase_orders").select("*").eq("id", payload.purchase_order_id).execute()
        if not po_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found.")
        po = po_res.data[0]
        if str(po["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can invoice this PO.")
        order_items = (
            self._supabase.table("order_items").select("*").eq("purchase_order_id", payload.purchase_order_id).execute()
        ).data or []
        from app.schemas.finance import InvoiceItemInput
        items = [
            InvoiceItemInput(
                description=str(it.get("description") or "Item"),
                quantity=float(it.get("quantity") or 1),
                unit=str(it.get("unit") or "pcs"),
                unit_price=float(it.get("unit_price") or 0),
                tax_rate=float(it.get("tax_rate") or 0),
            )
            for it in order_items
        ]
        return self.create_invoice(
            org_id,
            actor_id,
            role,
            InvoiceCreate(
                invoice_number=payload.invoice_number,
                buyer_org_id=str(po["buyer_org_id"]),
                purchase_order_id=payload.purchase_order_id,
                due_date=payload.due_date,
                currency=str(po.get("currency") or "INR"),
                is_interstate=payload.is_interstate,
                shipping_charges=float(po.get("shipping_charges") or 0),
                payment_terms=po.get("payment_terms"),
                items=items,
            ),
        )

    def get_invoice(self, org_id: str, invoice_id: str) -> dict[str, Any]:
        inv = self._get_invoice_raw(invoice_id)
        if org_id not in {str(inv["seller_org_id"]), str(inv["buyer_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
        items = (
            self._supabase.table("financial_invoice_items").select("*").eq("invoice_id", invoice_id).execute()
        ).data or []
        adj = (
            self._supabase.table("financial_adjustment_notes").select("*").eq("invoice_id", invoice_id).execute()
        ).data or []
        return {**inv, **self._invoice_financials(inv), "items": items, "adjustment_notes": adj}

    def approve_invoice(self, org_id: str, actor_id: str, role: str, invoice_id: str) -> dict[str, Any]:
        _check_finance_approver(role)
        inv = self.get_invoice(org_id, invoice_id)
        if inv["status"] not in {"draft", "submitted", "pending_verification", "under_review"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice cannot be approved in current status.")
        self._supabase.table("financial_invoices").update(
            {"status": "approved", "approved_by": actor_id, "approved_at": _now_iso()}
        ).eq("id", invoice_id).execute()
        return self.get_invoice(org_id, invoice_id)

    def reject_invoice(self, org_id: str, actor_id: str, role: str, invoice_id: str) -> dict[str, Any]:
        _check_finance_approver(role)
        self.get_invoice(org_id, invoice_id)
        self._supabase.table("financial_invoices").update({"status": "rejected"}).eq("id", invoice_id).execute()
        return self.get_invoice(org_id, invoice_id)

    # ---------- AR & AP Summaries & Aging ----------
    def _build_ledger_summary(self, org_id: str, side: str, currency: str = "INR") -> dict[str, Any]:
        all_inv = self.list_invoices(org_id)
        filtered = [
            i
            for i in all_inv
            if str(i.get("currency") or "INR").upper() == currency.upper()
            and (str(i["seller_org_id"]) == org_id if side == "ar" else str(i["buyer_org_id"]) == org_id)
            and i.get("status") not in {"cancelled", "rejected"}
        ]
        total_invoiced = sum((_d(i["total_amount"]) for i in filtered), Decimal("0.00"))
        total_verified_paid = sum((_d(i["verified_paid"]) for i in filtered), Decimal("0.00"))
        total_outstanding = sum((_d(i["outstanding_amount"]) for i in filtered), Decimal("0.00"))
        total_overdue = sum(
            (_d(i["outstanding_amount"]) for i in filtered if i.get("payment_status") == "overdue"),
            Decimal("0.00"),
        )
        total_disputed = sum((_d(i["disputed_amount"]) for i in filtered), Decimal("0.00"))
        aging: dict[str, Decimal] = {
            "not_due": Decimal("0.00"),
            "1_30_days": Decimal("0.00"),
            "31_60_days": Decimal("0.00"),
            "61_90_days": Decimal("0.00"),
            "above_90_days": Decimal("0.00"),
            "due_date_unknown": Decimal("0.00"),
        }
        for i in filtered:
            b = i.get("aging_bucket", "due_date_unknown")
            if b in aging:
                aging[b] += _d(i["outstanding_amount"])
        return {
            "currency": currency.upper(),
            "invoice_count": len(filtered),
            "total_invoiced": _f(total_invoiced),
            "total_verified_paid": _f(total_verified_paid),
            "total_outstanding": _f(total_outstanding),
            "total_overdue": _f(total_overdue),
            "total_disputed": _f(total_disputed),
            "aging": {k: _f(v) for k, v in aging.items()},
            "invoices": filtered,
        }

    def get_receivables_summary(self, org_id: str, currency: str = "INR") -> dict[str, Any]:
        return self._build_ledger_summary(org_id, "ar", currency)

    def get_payables_summary(self, org_id: str, currency: str = "INR") -> dict[str, Any]:
        return self._build_ledger_summary(org_id, "ap", currency)

    # ---------- Payments & Allocations ----------
    def list_payments(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("financial_payments").select("*").execute()).data or []
        mine = [r for r in rows if org_id in {str(r["buyer_org_id"]), str(r["seller_org_id"])}]
        mine.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return mine

    def create_payment(self, org_id: str, actor_id: str, role: str, payload: PaymentCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = (
            self._supabase.table("financial_payments").select("id, transaction_reference, utr_number").eq("buyer_org_id", org_id).execute()
        ).data or []
        if payload.transaction_reference and any(
            str(p.get("transaction_reference") or "").lower() == payload.transaction_reference.lower()
            for p in existing
        ):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate transaction reference.")
        if payload.utr_number and any(
            str(p.get("utr_number") or "").lower() == payload.utr_number.lower() for p in existing
        ):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate UTR number.")

        ref = f"PAY-{len(existing) + 1:04d}"
        return (
            self._supabase.table("financial_payments")
            .insert(
                {
                    "payment_reference": ref,
                    "invoice_id": payload.invoice_id,
                    "buyer_org_id": org_id,
                    "seller_org_id": payload.seller_org_id,
                    "payment_date": payload.payment_date or _today().isoformat(),
                    "amount": _f(_d(payload.amount)),
                    "currency": payload.currency.upper(),
                    "payment_method": payload.payment_method,
                    "transaction_reference": payload.transaction_reference,
                    "utr_number": payload.utr_number,
                    "notes": payload.notes,
                    "status": "recorded",
                    "recorded_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def verify_payment(self, org_id: str, actor_id: str, role: str, payment_id: str) -> dict[str, Any]:
        _check_finance_approver(role)
        res = self._supabase.table("financial_payments").select("*").eq("id", payment_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
        p = res.data[0]
        if org_id not in {str(p["buyer_org_id"]), str(p["seller_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
        if p["status"] == "reversed":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reversed payments cannot be verified.")
        return (
            self._supabase.table("financial_payments")
            .update({"status": "verified", "verified_by": actor_id, "verified_at": _now_iso()})
            .eq("id", payment_id)
            .execute()
        ).data[0]

    def reverse_payment(self, org_id: str, actor_id: str, role: str, payment_id: str) -> dict[str, Any]:
        _check_finance_approver(role)
        res = self._supabase.table("financial_payments").select("*").eq("id", payment_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
        p = res.data[0]
        if org_id not in {str(p["buyer_org_id"]), str(p["seller_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
        return (
            self._supabase.table("financial_payments").update({"status": "reversed"}).eq("id", payment_id).execute()
        ).data[0]

    def allocate_payment(self, org_id: str, actor_id: str, role: str, payment_id: str, payload: PaymentAllocateRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        p_res = self._supabase.table("financial_payments").select("*").eq("id", payment_id).execute()
        if not p_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
        p = p_res.data[0]
        if org_id not in {str(p["buyer_org_id"]), str(p["seller_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
        inv = self.get_invoice(org_id, payload.invoice_id)
        if str(p.get("currency") or "INR").upper() != str(inv.get("currency") or "INR").upper():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Currency mismatch between payment and invoice.")

        existing_allocs = (
            self._supabase.table("financial_payment_allocations").select("allocated_amount").eq("payment_id", payment_id).execute()
        ).data or []
        used = sum((_d(a.get("allocated_amount")) for a in existing_allocs), Decimal("0.00"))
        avail = _d(p["amount"]) - used
        req_amt = _d(payload.amount)
        if req_amt > avail:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Allocation ({req_amt}) exceeds unallocated payment amount ({avail}).")

        return (
            self._supabase.table("financial_payment_allocations")
            .insert(
                {
                    "payment_id": payment_id,
                    "invoice_id": payload.invoice_id,
                    "allocated_amount": _f(req_amt),
                    "currency": str(p.get("currency") or "INR").upper(),
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    # ---------- Adjustments (Credit / Debit Notes) ----------
    def list_adjustments(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("financial_adjustment_notes").select("*").execute()).data or []
        return [r for r in rows if org_id in {str(r["seller_org_id"]), str(r["buyer_org_id"])}]

    def create_adjustment(self, org_id: str, actor_id: str, role: str, payload: AdjustmentNoteCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        inv = self.get_invoice(org_id, payload.invoice_id)
        existing = (
            self._supabase.table("financial_adjustment_notes").select("id").eq("seller_org_id", str(inv["seller_org_id"])).execute()
        ).data or []
        prefix = "CN" if payload.note_type == "credit_note" else "DN"
        return (
            self._supabase.table("financial_adjustment_notes")
            .insert(
                {
                    "note_number": f"{prefix}-{len(existing) + 1:04d}",
                    "note_type": payload.note_type,
                    "invoice_id": payload.invoice_id,
                    "dispute_id": payload.dispute_id,
                    "seller_org_id": str(inv["seller_org_id"]),
                    "buyer_org_id": str(inv["buyer_org_id"]),
                    "reason": payload.reason,
                    "amount": _f(_d(payload.amount)),
                    "tax_adjustment": _f(_d(payload.tax_adjustment)),
                    "currency": str(inv.get("currency") or "INR"),
                    "status": "draft",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def approve_adjustment(self, org_id: str, actor_id: str, role: str, note_id: str) -> dict[str, Any]:
        _check_finance_approver(role)
        res = self._supabase.table("financial_adjustment_notes").select("*").eq("id", note_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Adjustment note not found.")
        return (
            self._supabase.table("financial_adjustment_notes")
            .update({"status": "approved", "approved_by": actor_id})
            .eq("id", note_id)
            .execute()
        ).data[0]

    # ---------- Dispute Payment Holds ----------
    def create_payment_hold(self, org_id: str, actor_id: str, role: str, invoice_id: str, payload: PaymentHoldCreate) -> dict[str, Any]:
        _check_finance_approver(role)
        inv = self.get_invoice(org_id, invoice_id)
        if _d(payload.disputed_amount) > _d(inv["total_amount"]):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Disputed amount cannot exceed original invoice total.")
        return (
            self._supabase.table("financial_payment_holds")
            .insert(
                {
                    "invoice_id": invoice_id,
                    "dispute_id": payload.dispute_id,
                    "organization_id": org_id,
                    "disputed_amount": _f(_d(payload.disputed_amount)),
                    "reason": payload.reason,
                    "status": "active",
                    "placed_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    # ---------- Reminders & Collections ----------
    def list_reminders(self, org_id: str) -> list[dict[str, Any]]:
        return (self._supabase.table("financial_reminders").select("*").eq("organization_id", org_id).execute()).data or []

    def create_reminder(self, org_id: str, actor_id: str, role: str, payload: ReminderCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_invoice(org_id, payload.invoice_id)
        return (
            self._supabase.table("financial_reminders")
            .insert(
                {
                    "invoice_id": payload.invoice_id,
                    "organization_id": org_id,
                    "channel": payload.channel,
                    "reminder_date": payload.reminder_date or _today().isoformat(),
                    "message": payload.message,
                    "delivery_status": "scheduled",  # never fake external delivery
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def create_collection_activity(self, org_id: str, actor_id: str, role: str, payload: CollectionActivityCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_invoice(org_id, payload.invoice_id)
        return (
            self._supabase.table("financial_collection_activities")
            .insert(
                {
                    "invoice_id": payload.invoice_id,
                    "organization_id": org_id,
                    "note": payload.note,
                    "next_follow_up_date": payload.next_follow_up_date,
                    "actor_id": actor_id,
                }
            )
            .execute()
        ).data[0]
