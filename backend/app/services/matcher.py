"""Pure deterministic document matching service with explainable confidence scores."""

from dataclasses import dataclass
from datetime import date
from typing import Any

LEGACY_CATEGORY_MAP = {
    "PO": "purchase_order",
    "DC": "delivery_challan",
    "AR": "acceptance_record",
    "INV": "invoice",
    "PAY": "payment_record",
}

EXPECTED_EDGE_FLOW: list[tuple[str, str, str]] = [
    ("purchase_order", "delivery_challan", "fulfills"),
    ("delivery_challan", "acceptance_record", "accepts"),
    ("acceptance_record", "invoice", "bills"),
    ("purchase_order", "invoice", "bills"),
    ("invoice", "payment_record", "settles"),
]


@dataclass
class SuggestedLink:
    source_document_id: str
    target_document_id: str
    link_type: str
    confidence: float
    reasons: list[str]


def _cat(doc: dict[str, Any]) -> str:
    raw = str(doc.get("doc_type") or "")
    return LEGACY_CATEGORY_MAP.get(raw, raw)


def _fields(doc: dict[str, Any]) -> dict[str, Any]:
    ej = doc.get("extracted_json") or {}
    if isinstance(ej, dict) and isinstance(ej.get("fields"), dict):
        return ej["fields"]
    return {}


def _refs(doc: dict[str, Any]) -> dict[str, Any]:
    ej = doc.get("extracted_json") or {}
    if isinstance(ej, dict) and isinstance(ej.get("document_references"), dict):
        return ej["document_references"]
    return {}


def _norm(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip().lower()


def _parse_date(val: Any) -> date | None:
    if not val:
        return None
    s = str(val).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _score_pair(src: dict[str, Any], dst: dict[str, Any], link_type: str) -> SuggestedLink | None:
    sf, df = _fields(src), _fields(dst)
    sr, dr = _refs(src), _refs(dst)
    src_cat, dst_cat = _cat(src), _cat(dst)

    score = 0.0
    reasons: list[str] = []

    # 1. Exact PO reference match
    src_po = _norm(sf.get("po_number") or sr.get("po_number") or (src.get("document_number") if src_cat == "purchase_order" else None))
    dst_po = _norm(df.get("related_po_number") or dr.get("po_number"))
    if src_po and dst_po and src_po == dst_po:
        score += 0.55
        reasons.append("PO reference matches exactly.")

    # 2. Exact DC reference match
    if src_cat == "delivery_challan":
        src_dc = _norm(sf.get("dc_number") or src.get("document_number"))
        dst_dc = _norm(df.get("related_dc_number") or dr.get("dc_number"))
        if src_dc and dst_dc and src_dc == dst_dc:
            score += 0.55
            reasons.append("Delivery Challan reference matches exactly.")

    # 3. Exact Invoice reference match
    if src_cat == "invoice" and dst_cat == "payment_record":
        src_inv = _norm(sf.get("invoice_number") or src.get("document_number"))
        dst_inv = _norm(df.get("related_invoice_number") or dr.get("invoice_number"))
        if src_inv and dst_inv and src_inv == dst_inv:
            score += 0.60
            reasons.append("Invoice reference matches exactly.")

    # 4. Buyer consistency
    src_buyer = _norm(sf.get("buyer_name") or src.get("party_name"))
    dst_buyer = _norm(df.get("buyer_name") or dst.get("party_name"))
    if src_buyer and dst_buyer and (src_buyer == dst_buyer or src_buyer in dst_buyer or dst_buyer in src_buyer):
        score += 0.20
        reasons.append("Buyer name is consistent.")

    # 5. Date proximity (within 90 days)
    src_date = _parse_date(sf.get("po_date") or sf.get("delivery_date") or sf.get("acceptance_date") or sf.get("invoice_date") or src.get("document_date"))
    dst_date = _parse_date(df.get("delivery_date") or df.get("acceptance_date") or df.get("invoice_date") or df.get("payment_date") or dst.get("document_date"))
    if src_date and dst_date:
        delta_days = (dst_date - src_date).days
        if 0 <= delta_days <= 90:
            score += 0.15
            reasons.append("Document date is within the expected transaction period.")
        elif -7 <= delta_days < 0:
            score += 0.05
            reasons.append("Document dates are closely aligned.")

    # 6. Amount consistency (non-payment pair)
    if dst_cat != "payment_record":
        sa = sf.get("total_amount") or src.get("total_amount")
        da = df.get("total_amount") or dst.get("total_amount")
        try:
            if sa is not None and da is not None and float(sa) > 0 and float(da) > 0:
                if abs(float(sa) - float(da)) < 0.01:
                    score += 0.15
                    reasons.append("Document total amounts match.")
        except (ValueError, TypeError):
            pass

    if not reasons:
        # Still allow low-confidence structural suggestion only if both belong to same chain
        reasons.append("Documents share the same transaction chain; manual review required.")
        score = 0.25

    confidence = round(min(score, 1.0), 4)
    return SuggestedLink(
        source_document_id=str(src["id"]),
        target_document_id=str(dst["id"]),
        link_type=link_type,
        confidence=confidence,
        reasons=reasons,
    )


def suggest_evidence_links(docs: list[dict[str, Any]]) -> list[SuggestedLink]:
    """Generate deterministic, explainable relationship suggestions for a chain's documents."""
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for doc in docs:
        by_cat.setdefault(_cat(doc), []).append(doc)

    suggestions: list[SuggestedLink] = []
    for src_cat, dst_cat, link_type in EXPECTED_EDGE_FLOW:
        src_docs = by_cat.get(src_cat, [])
        dst_docs = by_cat.get(dst_cat, [])
        for s in src_docs:
            for d in dst_docs:
                if s["id"] == d["id"]:
                    continue
                pair = _score_pair(s, d, link_type)
                if pair is not None:
                    suggestions.append(pair)
    return suggestions
