"""Deterministic Receivables Intelligence engine and Supabase-backed service."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.receivables import (
    ChainReceivablesResponse,
    InvoicePaymentStatus,
    InvoiceReceivableDetail,
    InvoiceReceivableItem,
    PaymentRecordItem,
    ReceivablesSummaryResponse,
)

LEGACY_CATEGORY_MAP = {
    "PO": "purchase_order",
    "DC": "delivery_challan",
    "AR": "acceptance_record",
    "INV": "invoice",
    "PAY": "payment_record",
}


def _d(val: Any) -> Decimal | None:
    if val is None or val == "":
        return None
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return None


def _cat(doc: dict[str, Any]) -> str:
    raw = str(doc.get("doc_type") or "")
    return LEGACY_CATEGORY_MAP.get(raw, raw)


def _fields(doc: dict[str, Any]) -> dict[str, Any]:
    ej = doc.get("extracted_json") or {}
    if isinstance(ej, dict) and isinstance(ej.get("fields"), dict):
        return ej["fields"]
    return {}


def _parse_date(val: Any) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def _fmt_inr(amount: Decimal, currency: str = "INR") -> str:
    symbol = "₹" if currency.upper() == "INR" else f"{currency.upper()} "
    return f"{symbol}{amount:,.2f}"


def compute_invoice_receivable(
    invoice_doc: dict[str, Any],
    chain_payment_docs: list[dict[str, Any]],
    chain_info: dict[str, Any] | None = None,
    buyer_info: dict[str, Any] | None = None,
    reconciliation_warnings: list[str] | None = None,
    as_of_date: date | None = None,
) -> InvoiceReceivableDetail:
    """Deterministically compute receivables status for a single invoice.

    Rules:
    - Only verified payments (`verification_status == 'verified'`) are summed.
    - Duplicate payment references (case-insensitive) are counted only once.
    - Never mark an invoice overdue when `due_date` is missing/unknown.
    """
    today = as_of_date or date.today()
    inv_fields = _fields(invoice_doc)
    inv_number = (
        str(inv_fields.get("invoice_number") or invoice_doc.get("document_number") or "").strip()
        or None
    )
    inv_date_obj = _parse_date(inv_fields.get("invoice_date") or invoice_doc.get("document_date"))
    due_date_obj = _parse_date(inv_fields.get("due_date") or invoice_doc.get("due_date"))
    currency = str(inv_fields.get("currency") or invoice_doc.get("currency") or "INR").upper()
    inv_amount = _d(inv_fields.get("total_amount")) or _d(invoice_doc.get("total_amount")) or Decimal("0.00")

    # Match payment docs either referencing this invoice number or belonging to same chain when no ref conflict
    matched_payments: list[PaymentRecordItem] = []
    seen_verified_refs: set[str] = set()
    verified_total = Decimal("0.00")
    last_pay_date: date | None = None
    unverified_count = 0
    duplicate_count = 0

    inv_num_norm = inv_number.lower() if inv_number else None

    for pdoc in chain_payment_docs:
        pf = _fields(pdoc)
        rel_inv = str(pf.get("related_invoice_number") or "").strip() or None
        if inv_num_norm and rel_inv and rel_inv.lower() != inv_num_norm:
            continue

        pay_ref = (
            str(
                pf.get("payment_reference")
                or pf.get("utr")
                or pf.get("transaction_reference")
                or pdoc.get("document_number")
                or ""
            ).strip()
            or None
        )
        pay_amount = _d(pf.get("amount_paid")) or _d(pf.get("total_amount")) or _d(pdoc.get("total_amount")) or Decimal("0.00")
        pay_date_obj = _parse_date(pf.get("payment_date") or pdoc.get("document_date"))
        pay_method = str(pf.get("payment_method") or "").strip() or None
        ver_status = str(pdoc.get("verification_status") or "pending")

        included = False
        exclusion_reason: str | None = None

        if ver_status != "verified":
            unverified_count += 1
            exclusion_reason = f"Payment record is {ver_status}; only verified payments are counted."
        elif pay_ref and pay_ref.lower() in seen_verified_refs:
            duplicate_count += 1
            exclusion_reason = f"Duplicate payment reference '{pay_ref}' excluded."
        else:
            if pay_ref:
                seen_verified_refs.add(pay_ref.lower())
            included = True
            verified_total += pay_amount
            if pay_date_obj and (last_pay_date is None or pay_date_obj > last_pay_date):
                last_pay_date = pay_date_obj

        matched_payments.append(
            PaymentRecordItem(
                document_id=str(pdoc["id"]),
                payment_reference=pay_ref,
                related_invoice_number=rel_inv,
                payment_date=pay_date_obj.isoformat() if pay_date_obj else None,
                amount_paid=float(pay_amount),
                currency=currency,
                payment_method=pay_method,
                verification_status=ver_status,
                included_in_total=included,
                exclusion_reason=exclusion_reason,
            )
        )

    outstanding = inv_amount - verified_total
    is_overdue = False
    days_overdue: int | None = None

    if outstanding < Decimal("0.00"):
        pay_status: InvoicePaymentStatus = "overpaid"
    elif outstanding == Decimal("0.00") and inv_amount > Decimal("0.00"):
        pay_status = "paid"
    elif due_date_obj is None:
        pay_status = "due_date_unknown"
    elif due_date_obj < today:
        pay_status = "overdue"
        is_overdue = True
        days_overdue = (today - due_date_obj).days
    elif verified_total > Decimal("0.00"):
        pay_status = "partially_paid"
    else:
        pay_status = "unpaid"

    label = inv_number or str(invoice_doc.get("file_name") or invoice_doc["id"])
    if pay_status == "overpaid":
        explanation = (
            f"Invoice {label} has verified payments of {_fmt_inr(verified_total, currency)} "
            f"against an invoice amount of {_fmt_inr(inv_amount, currency)} "
            f"(overpaid by {_fmt_inr(abs(outstanding), currency)})."
        )
    elif pay_status == "paid":
        explanation = (
            f"Invoice {label} of {_fmt_inr(inv_amount, currency)} is fully covered by "
            f"verified payment records."
        )
    else:
        explanation = (
            f"Invoice {label} has an outstanding balance of {_fmt_inr(outstanding, currency)}. "
            f"Verified payment records account for {_fmt_inr(verified_total, currency)} "
            f"of the {_fmt_inr(inv_amount, currency)} invoice amount."
        )
        if is_overdue and days_overdue is not None:
            explanation += f" It is {days_overdue} day(s) past its due date ({due_date_obj.isoformat()})."  # type: ignore[union-attr]
        elif due_date_obj is None:
            explanation += " Due date is unknown in the source document."

    return InvoiceReceivableDetail(
        invoice_id=str(invoice_doc["id"]),
        invoice_number=inv_number,
        chain_id=str(invoice_doc["chain_id"]) if invoice_doc.get("chain_id") else None,
        chain_code=str(chain_info["chain_code"]) if chain_info else None,
        buyer_id=str(buyer_info["id"]) if buyer_info else None,
        buyer_name=str(buyer_info["name"]) if buyer_info else None,
        invoice_date=inv_date_obj.isoformat() if inv_date_obj else None,
        due_date=due_date_obj.isoformat() if due_date_obj else None,
        currency=currency,
        invoice_amount=float(inv_amount),
        verified_payments_received=float(verified_total),
        outstanding_amount=float(outstanding),
        payment_status=pay_status,
        is_overdue=is_overdue,
        days_overdue=days_overdue,
        last_payment_date=last_pay_date.isoformat() if last_pay_date else None,
        payment_count=sum(1 for p in matched_payments if p.included_in_total),
        unverified_payment_count=unverified_count,
        duplicate_payment_count=duplicate_count,
        explanation=explanation,
        reconciliation_warnings=list(reconciliation_warnings or []),
        payments=matched_payments,
    )


def aggregate_receivables_summary(
    invoices: list[InvoiceReceivableItem],
) -> ReceivablesSummaryResponse:
    total_invoiced = Decimal("0.00")
    total_verified = Decimal("0.00")
    total_outstanding = Decimal("0.00")
    overdue_amount = Decimal("0.00")

    partially_paid = 0
    unpaid = 0
    paid = 0
    overpaid = 0
    overdue = 0
    due_date_unknown = 0

    for inv in invoices:
        inv_amt = _d(inv.invoice_amount) or Decimal("0.00")
        ver_amt = _d(inv.verified_payments_received) or Decimal("0.00")
        out_amt = _d(inv.outstanding_amount) or Decimal("0.00")

        total_invoiced += inv_amt
        total_verified += ver_amt
        if out_amt > Decimal("0.00"):
            total_outstanding += out_amt
        if inv.is_overdue and out_amt > Decimal("0.00"):
            overdue_amount += out_amt

        if inv.payment_status == "paid":
            paid += 1
        elif inv.payment_status == "overpaid":
            overpaid += 1
        elif inv.payment_status == "overdue":
            overdue += 1
        elif inv.payment_status == "due_date_unknown":
            due_date_unknown += 1
        elif inv.verified_payments_received > 0:
            partially_paid += 1
        else:
            unpaid += 1

    return ReceivablesSummaryResponse(
        total_invoiced_amount=float(total_invoiced),
        total_verified_payments=float(total_verified),
        total_outstanding_receivables=float(total_outstanding),
        overdue_receivables=float(overdue_amount),
        partially_paid_invoices=partially_paid,
        unpaid_invoices=unpaid,
        paid_invoices=paid,
        overpaid_invoices=overpaid,
        overdue_invoices=overdue,
        due_date_unknown_invoices=due_date_unknown,
        total_invoices=len(invoices),
    )


class ReceivablesService:
    """Organization-scoped Supabase service for Receivables Intelligence."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _load_org_context(self, org_id: str) -> tuple[
        dict[str, dict[str, Any]],
        dict[str, dict[str, Any]],
        list[dict[str, Any]],
        dict[str, list[str]],
    ]:
        chains_res = (
            self._supabase.table("transaction_chains")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        )
        chains = {str(c["id"]): c for c in (chains_res.data or [])}

        buyers_res = (
            self._supabase.table("counterparties")
            .select("id, name, company_name, email, phone, gstin")
            .eq("organization_id", org_id)
            .execute()
        )
        buyers = {str(b["id"]): b for b in (buyers_res.data or [])}

        docs_res = (
            self._supabase.table("documents")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        )
        docs = list(docs_res.data or [])

        disc_res = (
            self._supabase.table("reconciliation_discrepancies")
            .select("chain_id, message, resolved")
            .eq("organization_id", org_id)
            .execute()
        )
        warnings_by_chain: dict[str, list[str]] = {}
        for d in disc_res.data or []:
            if not bool(d.get("resolved", False)):
                cid = str(d.get("chain_id") or "")
                if cid:
                    warnings_by_chain.setdefault(cid, []).append(str(d.get("message") or ""))

        return chains, buyers, docs, warnings_by_chain

    def _compute_all_details(self, org_id: str) -> list[InvoiceReceivableDetail]:
        chains, buyers, docs, warnings_by_chain = self._load_org_context(org_id)
        invoices = [d for d in docs if _cat(d) == "invoice"]
        payments_by_chain: dict[str, list[dict[str, Any]]] = {}
        for d in docs:
            if _cat(d) == "payment_record" and d.get("chain_id"):
                payments_by_chain.setdefault(str(d["chain_id"]), []).append(d)

        details: list[InvoiceReceivableDetail] = []
        for inv in invoices:
            cid = str(inv["chain_id"]) if inv.get("chain_id") else ""
            chain_info = chains.get(cid)
            buyer_info = (
                buyers.get(str(chain_info["counterparty_id"]))
                if chain_info and chain_info.get("counterparty_id")
                else None
            )
            detail = compute_invoice_receivable(
                invoice_doc=inv,
                chain_payment_docs=payments_by_chain.get(cid, []),
                chain_info=chain_info,
                buyer_info=buyer_info,
                reconciliation_warnings=warnings_by_chain.get(cid, []),
            )
            details.append(detail)
        return details

    def get_summary(self, org_id: str) -> ReceivablesSummaryResponse:
        details = self._compute_all_details(org_id)
        return aggregate_receivables_summary(details)

    def list_invoices(
        self,
        org_id: str,
        search: str | None = None,
        payment_status: str | None = None,
        overdue_only: bool = False,
        chain_id: str | None = None,
        sort_by: str = "outstanding_amount",
        sort_dir: str = "desc",
    ) -> list[InvoiceReceivableItem]:
        details = self._compute_all_details(org_id)
        if chain_id:
            details = [d for d in details if d.chain_id == chain_id]
        if payment_status:
            details = [d for d in details if d.payment_status == payment_status]
        if overdue_only:
            details = [d for d in details if d.is_overdue]
        if search and search.strip():
            needle = search.strip().lower()
            details = [
                d
                for d in details
                if needle in str(d.invoice_number or "").lower()
                or needle in str(d.buyer_name or "").lower()
                or needle in str(d.chain_code or "").lower()
            ]

        reverse = sort_dir.lower() != "asc"
        if sort_by == "invoice_date":
            details.sort(key=lambda d: d.invoice_date or "", reverse=reverse)
        elif sort_by == "due_date":
            details.sort(key=lambda d: d.due_date or "", reverse=reverse)
        else:
            details.sort(key=lambda d: d.outstanding_amount, reverse=reverse)

        return [InvoiceReceivableItem(**d.model_dump(exclude={"payments"})) for d in details]

    def get_invoice_detail(self, org_id: str, invoice_id: str) -> InvoiceReceivableDetail:
        details = self._compute_all_details(org_id)
        match = next((d for d in details if d.invoice_id == invoice_id), None)
        if match is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invoice not found in this organization.",
            )
        return match

    def get_invoice_payments(self, org_id: str, invoice_id: str) -> list[PaymentRecordItem]:
        return self.get_invoice_detail(org_id, invoice_id).payments

    def get_chain_receivables(self, org_id: str, chain_id: str) -> ChainReceivablesResponse:
        chains, buyers, docs, warnings_by_chain = self._load_org_context(org_id)
        chain = chains.get(chain_id)
        if not chain:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction chain not found in this organization.",
            )
        buyer_info = (
            buyers.get(str(chain["counterparty_id"]))
            if chain.get("counterparty_id")
            else None
        )
        chain_docs = [d for d in docs if str(d.get("chain_id") or "") == chain_id]
        inv_docs = [d for d in chain_docs if _cat(d) == "invoice"]
        pay_docs = [d for d in chain_docs if _cat(d) == "payment_record"]
        warnings = warnings_by_chain.get(chain_id, [])

        inv_details = [
            compute_invoice_receivable(
                invoice_doc=inv,
                chain_payment_docs=pay_docs,
                chain_info=chain,
                buyer_info=buyer_info,
                reconciliation_warnings=warnings,
            )
            for inv in inv_docs
        ]

        all_payments: list[PaymentRecordItem] = []
        seen_ids: set[str] = set()
        for inv in inv_details:
            for p in inv.payments:
                if p.document_id not in seen_ids:
                    seen_ids.add(p.document_id)
                    all_payments.append(p)

        total_invoiced = sum((_d(i.invoice_amount) or Decimal("0.00")) for i in inv_details)
        total_verified = sum((_d(i.verified_payments_received) or Decimal("0.00")) for i in inv_details)
        outstanding = total_invoiced - total_verified

        if not inv_details:
            explanation = "No invoice documents are currently attached to this transaction."
        else:
            explanation = (
                f"Transaction {chain['chain_code']} has {len(inv_details)} invoice(s) totaling "
                f"{_fmt_inr(total_invoiced)}, verified payments of {_fmt_inr(total_verified)}, "
                f"and an outstanding balance of {_fmt_inr(outstanding)}."
            )

        return ChainReceivablesResponse(
            chain_id=chain_id,
            chain_code=str(chain["chain_code"]),
            total_invoiced=float(total_invoiced),
            total_verified_payments=float(total_verified),
            outstanding_amount=float(outstanding),
            missing_payment_evidence=len(pay_docs) == 0,
            invoices=inv_details,
            payments=all_payments,
            reconciliation_warnings=warnings,
            summary_explanation=explanation,
        )
