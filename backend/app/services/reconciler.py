"""Pure deterministic Python Reconciliation Engine for TRACEX AI."""

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.schemas.reconciliation import (
    ComparisonPanel,
    DiscrepancySeverity,
    ReconciliationOverallStatus,
)

LEGACY_CATEGORY_MAP = {
    "PO": "purchase_order",
    "DC": "delivery_challan",
    "AR": "acceptance_record",
    "INV": "invoice",
    "PAY": "payment_record",
}

CORE_CATEGORIES = [
    ("purchase_order", "Purchase Order"),
    ("delivery_challan", "Delivery Challan"),
    ("acceptance_record", "Acceptance Record"),
    ("invoice", "Invoice"),
    ("payment_record", "Payment Record"),
]


def _d(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return None


def _fmt_qty(val: Decimal) -> str:
    if val == val.to_integral_value():
        return str(int(val))
    return str(val.normalize())


def _cat(doc: dict[str, Any]) -> str:
    raw = str(doc.get("doc_type") or "")
    return LEGACY_CATEGORY_MAP.get(raw, raw)


def _fields(doc: dict[str, Any]) -> dict[str, Any]:
    ej = doc.get("extracted_json") or {}
    if isinstance(ej, dict) and isinstance(ej.get("fields"), dict):
        return ej["fields"]
    return {}


def _doc_qty(doc: dict[str, Any], line_items_by_doc: dict[str, list[dict[str, Any]]]) -> Decimal | None:
    fields = _fields(doc)
    cat = _cat(doc)
    # Prefer explicit category-specific quantity field if extracted
    explicit_keys = {
        "purchase_order": ("ordered_quantity", "quantity", "total_quantity"),
        "delivery_challan": ("delivered_quantity", "quantity", "total_quantity"),
        "acceptance_record": ("accepted_quantity", "quantity", "total_accepted_quantity"),
        "invoice": ("invoiced_quantity", "quantity", "total_quantity"),
    }
    for key in explicit_keys.get(cat, ("quantity",)):
        q = _d(fields.get(key))
        if q is not None:
            return q

    items = line_items_by_doc.get(str(doc["id"]), [])
    if items:
        total = Decimal("0.00")
        for it in items:
            q = _d(it.get("quantity"))
            if q is not None:
                total += q
        return total
    return None


def _doc_amount(doc: dict[str, Any]) -> Decimal | None:
    fields = _fields(doc)
    cat = _cat(doc)
    keys = ("amount_paid", "total_amount") if cat == "payment_record" else ("total_amount", "subtotal")
    for k in keys:
        a = _d(fields.get(k))
        if a is not None:
            return a
    return _d(doc.get("total_amount"))


@dataclass
class DiscrepancyDraft:
    comparison_type: str
    rule_code: str
    severity: DiscrepancySeverity
    message: str
    expected_value: str | None = None
    actual_value: str | None = None
    difference: str | None = None
    source_doc_id: str | None = None
    target_doc_id: str | None = None


@dataclass
class ReconciliationOutput:
    overall_status: ReconciliationOverallStatus
    completeness_score: float
    matched_rules_count: int
    failed_rules_count: int
    comparisons: list[ComparisonPanel] = field(default_factory=list)
    discrepancies: list[DiscrepancyDraft] = field(default_factory=list)
    financial_summary: dict[str, Any] = field(default_factory=dict)


def run_deterministic_reconciliation(
    docs: list[dict[str, Any]],
    line_items_by_doc: dict[str, list[dict[str, Any]]],
    confirmed_links: list[dict[str, Any]],
) -> ReconciliationOutput:
    """Execute deterministic 5-way reconciliation strictly from provided verified documents.

    Important rules:
    - Never deduct disputed goods automatically from the invoice amount.
    - Never assume an invoice is paid unless supported by payment records.
    - Never treat missing payment evidence as proof that no payment was made.
    """
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for d in docs:
        by_cat.setdefault(_cat(d), []).append(d)

    comparisons: list[ComparisonPanel] = []
    discrepancies: list[DiscrepancyDraft] = []
    matched = 0
    failed = 0

    # Completeness / missing documents
    present_core = sum(1 for key, _ in CORE_CATEGORIES if by_cat.get(key))
    completeness_score = round((present_core / len(CORE_CATEGORIES)) * 100.0, 2)

    for key, label in CORE_CATEGORIES:
        if not by_cat.get(key):
            severity: DiscrepancySeverity = "informational" if key == "payment_record" else "medium"
            msg = (
                f"{label} evidence is missing. This does not prove no payment was made."
                if key == "payment_record"
                else f"Expected supporting document missing: {label}."
            )
            discrepancies.append(
                DiscrepancyDraft(
                    comparison_type="missing_evidence",
                    rule_code=f"MISSING_{key.upper()}",
                    severity=severity,
                    message=msg,
                )
            )
            failed += 1

    # Unlinked documents detection
    linked_ids: set[str] = set()
    for lk in confirmed_links:
        linked_ids.add(str(lk["source_document_id"]))
        linked_ids.add(str(lk["target_document_id"]))
    if len(docs) > 1:
        for d in docs:
            if str(d["id"]) not in linked_ids:
                discrepancies.append(
                    DiscrepancyDraft(
                        comparison_type="missing_evidence",
                        rule_code="UNLINKED_DOCUMENT",
                        severity="medium",
                        message=f"Document '{d.get('file_name', d['id'])}' has no confirmed evidence link.",
                        source_doc_id=str(d["id"]),
                    )
                )

    po_docs = by_cat.get("purchase_order", [])
    dc_docs = by_cat.get("delivery_challan", [])
    ar_docs = by_cat.get("acceptance_record", [])
    inv_docs = by_cat.get("invoice", [])
    pay_docs = by_cat.get("payment_record", [])

    def _sum_qty(doc_list: list[dict[str, Any]]) -> Decimal | None:
        vals = [_doc_qty(d, line_items_by_doc) for d in doc_list]
        present = [v for v in vals if v is not None]
        if not present:
            return None
        return sum(present, Decimal("0.00"))

    def _sum_amt(doc_list: list[dict[str, Any]]) -> Decimal | None:
        vals = [_doc_amount(d) for d in doc_list]
        present = [v for v in vals if v is not None]
        if not present:
            return None
        return sum(present, Decimal("0.00"))

    po_qty = _sum_qty(po_docs)
    dc_qty = _sum_qty(dc_docs)
    ar_qty = _sum_qty(ar_docs)
    inv_qty = _sum_qty(inv_docs)
    inv_total = _sum_amt(inv_docs)
    paid_total = _sum_amt(pay_docs) or Decimal("0.00")

    po_id = str(po_docs[0]["id"]) if po_docs else None
    dc_id = str(dc_docs[0]["id"]) if dc_docs else None
    ar_id = str(ar_docs[0]["id"]) if ar_docs else None
    inv_id = str(inv_docs[0]["id"]) if inv_docs else None
    pay_id = str(pay_docs[0]["id"]) if pay_docs else None

    # A. Purchase Order vs Delivery Challan
    if po_qty is not None and dc_qty is not None:
        diff = dc_qty - po_qty
        if diff == 0:
            matched += 1
            comparisons.append(
                ComparisonPanel(
                    key="po_vs_dc",
                    title="Purchase Order vs Delivery Challan",
                    source_label="Ordered Qty",
                    target_label="Delivered Qty",
                    expected_value=f"{_fmt_qty(po_qty)} units",
                    actual_value=f"{_fmt_qty(dc_qty)} units",
                    difference="0 units",
                    status="matched",
                    summary=f"{_fmt_qty(po_qty)} ordered, {_fmt_qty(dc_qty)} delivered — no quantity discrepancy.",
                )
            )
        else:
            failed += 1
            code = "QTY_OVER_DELIVERY" if diff > 0 else "QTY_UNDELIVERED"
            sev: DiscrepancySeverity = "high" if diff > 0 else "medium"
            msg = (
                f"Over-delivery detected: {_fmt_qty(diff)} units delivered above PO."
                if diff > 0
                else f"Short delivery detected: {_fmt_qty(abs(diff))} units undelivered vs PO."
            )
            comparisons.append(
                ComparisonPanel(
                    key="po_vs_dc",
                    title="Purchase Order vs Delivery Challan",
                    source_label="Ordered Qty",
                    target_label="Delivered Qty",
                    expected_value=f"{_fmt_qty(po_qty)} units",
                    actual_value=f"{_fmt_qty(dc_qty)} units",
                    difference=f"{_fmt_qty(diff)} units",
                    status="discrepancy",
                    summary=msg,
                )
            )
            discrepancies.append(
                DiscrepancyDraft(
                    comparison_type="po_vs_dc",
                    rule_code=code,
                    severity=sev,
                    message=msg,
                    expected_value=f"{_fmt_qty(po_qty)} units",
                    actual_value=f"{_fmt_qty(dc_qty)} units",
                    difference=f"{_fmt_qty(diff)} units",
                    source_doc_id=po_id,
                    target_doc_id=dc_id,
                )
            )
    else:
        comparisons.append(
            ComparisonPanel(
                key="po_vs_dc",
                title="Purchase Order vs Delivery Challan",
                source_label="Ordered Qty",
                target_label="Delivered Qty",
                status="missing_evidence",
                summary="PO or Delivery Challan quantity is missing.",
            )
        )

    # B. Delivery Challan vs Acceptance Record
    if dc_qty is not None and ar_qty is not None:
        diff = dc_qty - ar_qty
        if diff == 0:
            matched += 1
            comparisons.append(
                ComparisonPanel(
                    key="dc_vs_ar",
                    title="Delivery Challan vs Acceptance Record",
                    source_label="Delivered Qty",
                    target_label="Accepted Qty",
                    expected_value=f"{_fmt_qty(dc_qty)} units",
                    actual_value=f"{_fmt_qty(ar_qty)} units",
                    difference="0 units",
                    status="matched",
                    summary=f"{_fmt_qty(dc_qty)} delivered, {_fmt_qty(ar_qty)} accepted — no discrepancy.",
                )
            )
        else:
            failed += 1
            msg = (
                f"{_fmt_qty(dc_qty)} delivered, {_fmt_qty(ar_qty)} accepted — "
                f"{_fmt_qty(abs(diff))}-unit discrepancy."
            )
            comparisons.append(
                ComparisonPanel(
                    key="dc_vs_ar",
                    title="Delivery Challan vs Acceptance Record",
                    source_label="Delivered Qty",
                    target_label="Accepted Qty",
                    expected_value=f"{_fmt_qty(dc_qty)} units",
                    actual_value=f"{_fmt_qty(ar_qty)} units",
                    difference=f"{_fmt_qty(abs(diff))} units",
                    status="discrepancy",
                    summary=msg,
                )
            )
            discrepancies.append(
                DiscrepancyDraft(
                    comparison_type="dc_vs_ar",
                    rule_code="QTY_DC_AR_DISCREPANCY",
                    severity="high",
                    message=msg,
                    expected_value=f"{_fmt_qty(dc_qty)} units",
                    actual_value=f"{_fmt_qty(ar_qty)} units",
                    difference=f"{_fmt_qty(abs(diff))} units",
                    source_doc_id=dc_id,
                    target_doc_id=ar_id,
                )
            )
    else:
        comparisons.append(
            ComparisonPanel(
                key="dc_vs_ar",
                title="Delivery Challan vs Acceptance Record",
                source_label="Delivered Qty",
                target_label="Accepted Qty",
                status="missing_evidence",
                summary="Delivery Challan or Acceptance Record quantity is missing.",
            )
        )

    # C. Acceptance Record vs Invoice
    if ar_qty is not None and inv_qty is not None:
        diff = inv_qty - ar_qty
        if diff == 0:
            matched += 1
            comparisons.append(
                ComparisonPanel(
                    key="ar_vs_inv",
                    title="Acceptance Record vs Invoice",
                    source_label="Accepted Qty",
                    target_label="Invoiced Qty",
                    expected_value=f"{_fmt_qty(ar_qty)} units",
                    actual_value=f"{_fmt_qty(inv_qty)} units",
                    difference="0 units",
                    status="matched",
                    summary=f"{_fmt_qty(ar_qty)} accepted, {_fmt_qty(inv_qty)} invoiced — matched.",
                )
            )
        else:
            failed += 1
            msg = (
                f"{_fmt_qty(ar_qty)} accepted, {_fmt_qty(inv_qty)} invoiced — "
                f"{_fmt_qty(diff)} units invoiced beyond accepted quantity."
                if diff > 0
                else f"{_fmt_qty(ar_qty)} accepted, {_fmt_qty(inv_qty)} invoiced — "
                f"{_fmt_qty(abs(diff))} accepted units not yet invoiced."
            )
            comparisons.append(
                ComparisonPanel(
                    key="ar_vs_inv",
                    title="Acceptance Record vs Invoice",
                    source_label="Accepted Qty",
                    target_label="Invoiced Qty",
                    expected_value=f"{_fmt_qty(ar_qty)} units",
                    actual_value=f"{_fmt_qty(inv_qty)} units",
                    difference=f"{_fmt_qty(abs(diff))} units",
                    status="discrepancy",
                    summary=msg,
                )
            )
            discrepancies.append(
                DiscrepancyDraft(
                    comparison_type="ar_vs_inv",
                    rule_code="QTY_INV_EXCEEDS_ACCEPTED" if diff > 0 else "QTY_INV_BELOW_ACCEPTED",
                    severity="critical" if diff > 0 else "medium",
                    message=msg,
                    expected_value=f"{_fmt_qty(ar_qty)} units",
                    actual_value=f"{_fmt_qty(inv_qty)} units",
                    difference=f"{_fmt_qty(abs(diff))} units",
                    source_doc_id=ar_id,
                    target_doc_id=inv_id,
                )
            )
    else:
        comparisons.append(
            ComparisonPanel(
                key="ar_vs_inv",
                title="Acceptance Record vs Invoice",
                source_label="Accepted Qty",
                target_label="Invoiced Qty",
                status="missing_evidence",
                summary="Acceptance Record or Invoice quantity is missing.",
            )
        )

    # D. Invoice vs Payment Records (NEVER deduct disputed goods automatically)
    outstanding: Decimal | None = None
    if inv_total is not None:
        outstanding = inv_total - paid_total
        if outstanding == 0:
            matched += 1
            comparisons.append(
                ComparisonPanel(
                    key="inv_vs_pay",
                    title="Invoice vs Payment Records",
                    source_label="Invoice Total",
                    target_label="Verified Payments",
                    expected_value=f"{inv_total:.2f}",
                    actual_value=f"{paid_total:.2f}",
                    difference="0.00",
                    status="matched",
                    summary="Invoice total matches verified payment records.",
                )
            )
        elif outstanding > 0:
            failed += 1
            msg = (
                f"Invoice {inv_total:.2f}, received {paid_total:.2f} — "
                f"{outstanding:.2f} outstanding."
            )
            comparisons.append(
                ComparisonPanel(
                    key="inv_vs_pay",
                    title="Invoice vs Payment Records",
                    source_label="Invoice Total",
                    target_label="Verified Payments",
                    expected_value=f"{inv_total:.2f}",
                    actual_value=f"{paid_total:.2f}",
                    difference=f"{outstanding:.2f}",
                    status="discrepancy",
                    summary=msg,
                )
            )
            discrepancies.append(
                DiscrepancyDraft(
                    comparison_type="inv_vs_pay",
                    rule_code="PAYMENT_PARTIAL_OUTSTANDING" if paid_total > 0 else "PAYMENT_UNPAID_OR_MISSING",
                    severity="high" if paid_total > 0 else "medium",
                    message=msg,
                    expected_value=f"{inv_total:.2f}",
                    actual_value=f"{paid_total:.2f}",
                    difference=f"{outstanding:.2f}",
                    source_doc_id=inv_id,
                    target_doc_id=pay_id,
                )
            )
        else:
            failed += 1
            overpaid = abs(outstanding)
            msg = f"Overpayment detected: {overpaid:.2f} received above invoice total."
            comparisons.append(
                ComparisonPanel(
                    key="inv_vs_pay",
                    title="Invoice vs Payment Records",
                    source_label="Invoice Total",
                    target_label="Verified Payments",
                    expected_value=f"{inv_total:.2f}",
                    actual_value=f"{paid_total:.2f}",
                    difference=f"+{overpaid:.2f}",
                    status="discrepancy",
                    summary=msg,
                )
            )
            discrepancies.append(
                DiscrepancyDraft(
                    comparison_type="inv_vs_pay",
                    rule_code="PAYMENT_OVERPAYMENT",
                    severity="critical",
                    message=msg,
                    expected_value=f"{inv_total:.2f}",
                    actual_value=f"{paid_total:.2f}",
                    difference=f"{overpaid:.2f}",
                    source_doc_id=inv_id,
                    target_doc_id=pay_id,
                )
            )
    else:
        comparisons.append(
            ComparisonPanel(
                key="inv_vs_pay",
                title="Invoice vs Payment Records",
                source_label="Invoice Total",
                target_label="Verified Payments",
                status="missing_evidence",
                summary="Invoice total is missing; cannot calculate outstanding balance.",
            )
        )

    # Determine overall transaction health
    has_critical = any(d.severity == "critical" for d in discrepancies)
    has_non_info = any(d.severity in {"critical", "high", "medium"} for d in discrepancies)
    if has_critical:
        overall: ReconciliationOverallStatus = "disputed"
    elif present_core < len(CORE_CATEGORIES):
        overall = "incomplete_evidence"
    elif has_non_info:
        overall = "attention_required"
    else:
        overall = "verified"

    return ReconciliationOutput(
        overall_status=overall,
        completeness_score=completeness_score,
        matched_rules_count=matched,
        failed_rules_count=failed,
        comparisons=comparisons,
        discrepancies=discrepancies,
        financial_summary={
            "invoice_total": float(inv_total) if inv_total is not None else None,
            "verified_payments": float(paid_total),
            "outstanding_balance": float(outstanding) if outstanding is not None else None,
        },
    )
