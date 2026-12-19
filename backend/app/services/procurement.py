"""Service layer for Phase C: Requirements, RFQs, Quotations, Negotiations & Awards."""

from datetime import date, datetime, timezone
import logging
from typing import Any
import uuid

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.procurement import (
    AwardRequest,
    ComparisonRow,
    NegotiationCreateRequest,
    NegotiationRespondRequest,
    QuotationCreate,
    QuotationItemIn,
    QuotationReviseRequest,
    RequirementCreate,
    RequirementUpdate,
    RfqComparisonResponse,
    RfqCreate,
    RfqUpdate,
)

logger = logging.getLogger("tracex.procurement")

LOCKED_QUOTATION_STATUSES = {"accepted", "rejected", "withdrawn"}


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewers cannot modify procurement records.",
        )


def _calc_totals(
    items: list[QuotationItemIn], discount_amount: float, shipping_charges: float
) -> tuple[float, float, float, list[dict[str, Any]]]:
    subtotal = 0.0
    tax_total = 0.0
    rows: list[dict[str, Any]] = []
    for it in items:
        line_sub = round(it.quantity * it.unit_price, 2)
        line_tax = round(line_sub * (it.tax_rate / 100.0), 2)
        subtotal += line_sub
        tax_total += line_tax
        rows.append(
            {
                "description": it.description,
                "quantity": it.quantity,
                "unit": it.unit,
                "unit_price": it.unit_price,
                "tax_rate": it.tax_rate,
                "line_total": round(line_sub + line_tax, 2),
            }
        )
    grand = max(0.0, round(subtotal - discount_amount + tax_total + shipping_charges, 2))
    return round(subtotal, 2), round(tax_total, 2), grand, rows


class ProcurementService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _org_names(self) -> dict[str, str]:
        profiles = self._supabase.table("business_profiles").select("organization_id, company_name").execute()
        mapping = {str(p["organization_id"]): str(p["company_name"]) for p in (profiles.data or [])}
        orgs = self._supabase.table("organizations").select("id, name").execute()
        for o in orgs.data or []:
            mapping.setdefault(str(o["id"]), str(o["name"]))
        return mapping

    def _log_event(self, org_id: str, actor_id: str, rfq_id: str | None, event_type: str, payload: dict[str, Any]) -> None:
        try:
            self._supabase.table("rfq_activity_events").insert(
                {
                    "organization_id": org_id,
                    "rfq_id": rfq_id,
                    "actor_id": actor_id,
                    "event_type": event_type,
                    "payload": payload,
                }
            ).execute()
        except Exception as exc:
            logger.warning("Failed to write RFQ activity event %s: %s", event_type, exc)

    # ---------- Requirements ----------
    def list_requirements(self, org_id: str, mine_only: bool = False, search: str | None = None) -> list[dict[str, Any]]:
        res = self._supabase.table("business_requirements").select("*").execute()
        rows = list(res.data or [])
        if mine_only:
            rows = [r for r in rows if str(r["organization_id"]) == org_id]
        else:
            rows = [
                r for r in rows
                if str(r["organization_id"]) == org_id
                or (r.get("visibility") == "public" and r.get("status") != "draft")
            ]
        if search and search.strip():
            needle = search.strip().lower()
            rows = [
                r for r in rows
                if needle in str(r.get("title") or "").lower()
                or needle in str(r.get("industry") or "").lower()
                or needle in str(r.get("description") or "").lower()
            ]
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        names = self._org_names()
        for r in rows:
            r["company_name"] = names.get(str(r["organization_id"]), "")
        return rows

    def create_requirement(self, org_id: str, actor_id: str, role: str, payload: RequirementCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        data = payload.model_dump(exclude={"items"})
        data["organization_id"] = org_id
        data["created_by"] = actor_id
        data["status"] = "draft"
        res = self._supabase.table("business_requirements").insert(data).execute()
        row = res.data[0]
        req_id = str(row["id"])
        for it in payload.items:
            self._supabase.table("requirement_items").insert(
                {**it.model_dump(), "requirement_id": req_id, "organization_id": org_id}
            ).execute()
        return row

    def get_requirement(self, org_id: str, req_id: str) -> dict[str, Any]:
        res = self._supabase.table("business_requirements").select("*").eq("id", req_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
        row = res.data[0]
        if str(row["organization_id"]) != org_id and not (row.get("visibility") == "public" and row.get("status") != "draft"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
        items = self._supabase.table("requirement_items").select("*").eq("requirement_id", req_id).execute()
        row["items"] = list(items.data or [])
        return row

    def update_requirement(self, org_id: str, role: str, req_id: str, payload: RequirementUpdate) -> dict[str, Any]:
        _check_not_viewer(role)
        ex = self._supabase.table("business_requirements").select("*").eq("id", req_id).eq("organization_id", org_id).execute()
        if not ex.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            self._supabase.table("business_requirements").update(updates).eq("id", req_id).eq("organization_id", org_id).execute()
        return self.get_requirement(org_id, req_id)

    def set_requirement_status(self, org_id: str, role: str, req_id: str, new_status: str) -> dict[str, Any]:
        _check_not_viewer(role)
        ex = self._supabase.table("business_requirements").select("*").eq("id", req_id).eq("organization_id", org_id).execute()
        if not ex.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
        self._supabase.table("business_requirements").update({"status": new_status}).eq("id", req_id).eq("organization_id", org_id).execute()
        return self.get_requirement(org_id, req_id)

    # ---------- RFQs ----------
    def _can_view_rfq(self, org_id: str, rfq: dict[str, Any]) -> bool:
        if str(rfq["organization_id"]) == org_id:
            return True
        if rfq.get("status") == "draft":
            return False
        if rfq.get("visibility") == "public":
            return True
        invs = (
            self._supabase.table("rfq_invitations")
            .select("id")
            .eq("rfq_id", str(rfq["id"]))
            .eq("supplier_org_id", org_id)
            .execute()
        )
        return bool(invs.data)

    def list_rfqs(self, org_id: str, mine_only: bool = False) -> list[dict[str, Any]]:
        res = self._supabase.table("rfqs").select("*").execute()
        rows = list(res.data or [])
        if mine_only:
            rows = [r for r in rows if str(r["organization_id"]) == org_id]
        else:
            rows = [r for r in rows if self._can_view_rfq(org_id, r)]
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        names = self._org_names()
        for r in rows:
            r["buyer_name"] = names.get(str(r["organization_id"]), "")
        return rows

    def create_rfq(self, org_id: str, actor_id: str, role: str, payload: RfqCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = self._supabase.table("rfqs").select("id").eq("organization_id", org_id).execute()
        code = f"RFQ-{len(existing.data or []) + 1:04d}"
        data = payload.model_dump(exclude={"items"})
        data["organization_id"] = org_id
        data["rfq_code"] = code
        data["status"] = "draft"
        data["created_by"] = actor_id
        res = self._supabase.table("rfqs").insert(data).execute()
        row = res.data[0]
        rfq_id = str(row["id"])
        for it in payload.items:
            self._supabase.table("rfq_items").insert(
                {**it.model_dump(), "rfq_id": rfq_id, "organization_id": org_id}
            ).execute()
        self._log_event(org_id, actor_id, rfq_id, "rfq.created", {"rfq_code": code})
        return row

    def get_rfq(self, org_id: str, rfq_id: str) -> dict[str, Any]:
        res = self._supabase.table("rfqs").select("*").eq("id", rfq_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found.")
        row = res.data[0]
        if not self._can_view_rfq(org_id, row):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found.")
        # Record real view event if invited supplier views it
        if str(row["organization_id"]) != org_id:
            inv = (
                self._supabase.table("rfq_invitations")
                .select("*")
                .eq("rfq_id", rfq_id)
                .eq("supplier_org_id", org_id)
                .execute()
            )
            if inv.data and inv.data[0].get("status") == "invited":
                self._supabase.table("rfq_invitations").update(
                    {"status": "viewed", "viewed_at": datetime.now(timezone.utc).isoformat()}
                ).eq("id", inv.data[0]["id"]).execute()
        items = self._supabase.table("rfq_items").select("*").eq("rfq_id", rfq_id).execute()
        row["items"] = list(items.data or [])
        return row

    def publish_rfq(self, org_id: str, actor_id: str, role: str, rfq_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        ex = self._supabase.table("rfqs").select("*").eq("id", rfq_id).eq("organization_id", org_id).execute()
        if not ex.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found.")
        self._supabase.table("rfqs").update({"status": "open"}).eq("id", rfq_id).eq("organization_id", org_id).execute()
        self._log_event(org_id, actor_id, rfq_id, "rfq.published", {})
        return self.get_rfq(org_id, rfq_id)

    def invite_suppliers(self, org_id: str, actor_id: str, role: str, rfq_id: str, supplier_org_ids: list[str]) -> list[dict[str, Any]]:
        _check_not_viewer(role)
        ex = self._supabase.table("rfqs").select("*").eq("id", rfq_id).eq("organization_id", org_id).execute()
        if not ex.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found.")
        created: list[dict[str, Any]] = []
        for sid in supplier_org_ids:
            if sid == org_id:
                continue
            dup = self._supabase.table("rfq_invitations").select("id").eq("rfq_id", rfq_id).eq("supplier_org_id", sid).execute()
            if dup.data:
                continue
            r = self._supabase.table("rfq_invitations").insert(
                {"rfq_id": rfq_id, "buyer_org_id": org_id, "supplier_org_id": sid, "status": "invited", "invited_by": actor_id}
            ).execute()
            created.append(r.data[0])
        self._log_event(org_id, actor_id, rfq_id, "rfq.suppliers_invited", {"count": len(created)})
        return created

    def list_invitations(self, org_id: str, rfq_id: str) -> list[dict[str, Any]]:
        ex = self._supabase.table("rfqs").select("*").eq("id", rfq_id).eq("organization_id", org_id).execute()
        if not ex.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found.")
        res = self._supabase.table("rfq_invitations").select("*").eq("rfq_id", rfq_id).execute()
        names = self._org_names()
        rows = list(res.data or [])
        for r in rows:
            r["supplier_name"] = names.get(str(r["supplier_org_id"]), "")
        return rows

    # ---------- Quotations ----------
    def list_quotations(self, org_id: str) -> list[dict[str, Any]]:
        b_res = self._supabase.table("quotations").select("*").eq("buyer_org_id", org_id).execute()
        s_res = self._supabase.table("quotations").select("*").eq("supplier_org_id", org_id).execute()
        seen: set[str] = set()
        rows: list[dict[str, Any]] = []
        names = self._org_names()
        for r in list(b_res.data or []) + list(s_res.data or []):
            qid = str(r["id"])
            if qid in seen:
                continue
            seen.add(qid)
            r["supplier_name"] = names.get(str(r["supplier_org_id"]), "")
            r["buyer_name"] = names.get(str(r["buyer_org_id"]), "")
            rows.append(r)
        return rows

    def create_quotation(self, org_id: str, actor_id: str, role: str, rfq_id: str, payload: QuotationCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        rfq_res = self._supabase.table("rfqs").select("*").eq("id", rfq_id).execute()
        if not rfq_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found.")
        rfq = rfq_res.data[0]
        if not self._can_view_rfq(org_id, rfq):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to quote on this RFQ.")
        if rfq.get("status") not in {"open", "published", "under_evaluation"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="RFQ is not accepting quotations.")
        if str(rfq["organization_id"]) == org_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot submit a quotation to your own RFQ.")
        if rfq.get("submission_deadline"):
            try:
                if date.fromisoformat(str(rfq["submission_deadline"])[:10]) < date.today():
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="RFQ submission deadline has passed.")
            except ValueError:
                pass

        dup = self._supabase.table("quotations").select("id").eq("rfq_id", rfq_id).eq("supplier_org_id", org_id).execute()
        if dup.data:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Quotation already submitted for this RFQ. Use revise instead.")

        subtotal, tax_amt, grand, item_rows = _calc_totals(payload.items, payload.discount_amount, payload.shipping_charges)
        q_status = "submitted" if payload.submit_immediately else "draft"
        res = self._supabase.table("quotations").insert(
            {
                "rfq_id": rfq_id,
                "buyer_org_id": str(rfq["organization_id"]),
                "supplier_org_id": org_id,
                "reference_number": payload.reference_number.strip(),
                "version_number": 1,
                "subtotal": subtotal,
                "discount_amount": payload.discount_amount,
                "tax_amount": tax_amt,
                "shipping_charges": payload.shipping_charges,
                "total_amount": grand,
                "currency": payload.currency.upper(),
                "lead_time_days": payload.lead_time_days,
                "payment_terms": payload.payment_terms,
                "warranty_terms": payload.warranty_terms,
                "valid_until": payload.valid_until,
                "remarks": payload.remarks,
                "is_shortlisted": False,
                "status": q_status,
                "created_by": actor_id,
            }
        ).execute()
        q = res.data[0]
        qid = str(q["id"])
        for ir in item_rows:
            self._supabase.table("quotation_items").insert({**ir, "quotation_id": qid}).execute()
        self._supabase.table("quotation_versions").insert(
            {"quotation_id": qid, "version_number": 1, "snapshot_json": {**q, "items": item_rows}, "created_by": actor_id}
        ).execute()
        if q_status == "submitted":
            inv = self._supabase.table("rfq_invitations").select("id").eq("rfq_id", rfq_id).eq("supplier_org_id", org_id).execute()
            if inv.data:
                self._supabase.table("rfq_invitations").update({"status": "quoted"}).eq("id", inv.data[0]["id"]).execute()
        self._log_event(org_id, actor_id, rfq_id, "quotation.created", {"quotation_id": qid, "status": q_status})
        return q

    def get_quotation(self, org_id: str, quotation_id: str) -> dict[str, Any]:
        res = self._supabase.table("quotations").select("*").eq("id", quotation_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
        q = res.data[0]
        if org_id not in {str(q["buyer_org_id"]), str(q["supplier_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
        q["items"] = list((self._supabase.table("quotation_items").select("*").eq("quotation_id", quotation_id).execute()).data or [])
        q["versions"] = list((self._supabase.table("quotation_versions").select("*").eq("quotation_id", quotation_id).execute()).data or [])
        return q

    def revise_quotation(self, org_id: str, actor_id: str, role: str, quotation_id: str, payload: QuotationReviseRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        q = self.get_quotation(org_id, quotation_id)
        if str(q["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the submitting supplier can revise a quotation.")
        if q.get("status") in LOCKED_QUOTATION_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Accepted, rejected, or withdrawn quotations cannot be modified.")
        subtotal, tax_amt, grand, item_rows = _calc_totals(payload.items, payload.discount_amount, payload.shipping_charges)
        new_ver = int(q.get("version_number") or 1) + 1
        updates = {
            "version_number": new_ver,
            "subtotal": subtotal,
            "discount_amount": payload.discount_amount,
            "tax_amount": tax_amt,
            "shipping_charges": payload.shipping_charges,
            "total_amount": grand,
            "lead_time_days": payload.lead_time_days,
            "payment_terms": payload.payment_terms,
            "remarks": payload.remarks,
            "status": "revised",
        }
        self._supabase.table("quotations").update(updates).eq("id", quotation_id).execute()
        self._supabase.table("quotation_versions").insert(
            {"quotation_id": quotation_id, "version_number": new_ver, "snapshot_json": {**q, **updates, "items": item_rows}, "created_by": actor_id}
        ).execute()
        self._log_event(org_id, actor_id, str(q["rfq_id"]), "quotation.revised", {"quotation_id": quotation_id, "version": new_ver})
        return self.get_quotation(org_id, quotation_id)

    def submit_or_withdraw(self, org_id: str, actor_id: str, role: str, quotation_id: str, target_status: str) -> dict[str, Any]:
        _check_not_viewer(role)
        q = self.get_quotation(org_id, quotation_id)
        if str(q["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the submitting supplier can perform this action.")
        if q.get("status") == "accepted":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Accepted quotations are locked.")
        self._supabase.table("quotations").update({"status": target_status}).eq("id", quotation_id).execute()
        self._log_event(org_id, actor_id, str(q["rfq_id"]), f"quotation.{target_status}", {"quotation_id": quotation_id})
        return self.get_quotation(org_id, quotation_id)

    # ---------- Comparison ----------
    def compare_rfq_quotations(self, org_id: str, rfq_id: str) -> RfqComparisonResponse:
        rfq_res = self._supabase.table("rfqs").select("*").eq("id", rfq_id).eq("organization_id", org_id).execute()
        if not rfq_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found in your organization.")
        rfq = rfq_res.data[0]
        q_res = self._supabase.table("quotations").select("*").eq("rfq_id", rfq_id).execute()
        names = self._org_names()
        rows: list[ComparisonRow] = []
        for q in (q_res.data or []):
            if q.get("status") in {"draft", "withdrawn"}:
                continue
            rows.append(
                ComparisonRow(
                    quotation_id=str(q["id"]),
                    supplier_org_id=str(q["supplier_org_id"]),
                    supplier_name=names.get(str(q["supplier_org_id"]), "Supplier"),
                    reference_number=str(q["reference_number"]),
                    version_number=int(q.get("version_number") or 1),
                    total_amount=float(q.get("total_amount") or 0),
                    discount_amount=float(q.get("discount_amount") or 0),
                    tax_amount=float(q.get("tax_amount") or 0),
                    shipping_charges=float(q.get("shipping_charges") or 0),
                    currency=str(q.get("currency") or "INR"),
                    lead_time_days=q.get("lead_time_days"),
                    payment_terms=q.get("payment_terms"),
                    warranty_terms=q.get("warranty_terms"),
                    valid_until=str(q["valid_until"]) if q.get("valid_until") else None,
                    is_shortlisted=bool(q.get("is_shortlisted", False)),
                    status=str(q.get("status") or "submitted"),
                )
            )
        rows.sort(key=lambda r: r.total_amount)
        lowest = rows[0].total_amount if rows else None
        highest = rows[-1].total_amount if rows else None
        return RfqComparisonResponse(
            rfq_id=rfq_id,
            rfq_code=str(rfq["rfq_code"]),
            quotation_count=len(rows),
            rows=rows,
            summary={
                "lowest_total": lowest,
                "highest_total": highest,
                "shortlisted_count": sum(1 for r in rows if r.is_shortlisted),
                "note": "Price is only one factor; evaluate lead time, payment terms, warranty, and compliance before awarding.",
            },
        )

    # ---------- Negotiations ----------
    def create_negotiation(self, org_id: str, actor_id: str, role: str, quotation_id: str, payload: NegotiationCreateRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        q = self.get_quotation(org_id, quotation_id)
        if str(q["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer can initiate negotiation.")
        if q.get("status") in LOCKED_QUOTATION_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot negotiate a locked quotation.")
        res = self._supabase.table("quotation_negotiations").insert(
            {
                "quotation_id": quotation_id,
                "rfq_id": str(q["rfq_id"]),
                "buyer_org_id": org_id,
                "supplier_org_id": str(q["supplier_org_id"]),
                "proposed_price": payload.proposed_price,
                "proposed_lead_time_days": payload.proposed_lead_time_days,
                "proposed_payment_terms": payload.proposed_payment_terms,
                "message": payload.message,
                "status": "open",
                "created_by": actor_id,
            }
        ).execute()
        self._supabase.table("quotations").update({"status": "negotiation"}).eq("id", quotation_id).execute()
        self._log_event(org_id, actor_id, str(q["rfq_id"]), "negotiation.requested", {"quotation_id": quotation_id})
        return res.data[0]

    def list_negotiations(self, org_id: str, quotation_id: str) -> list[dict[str, Any]]:
        self.get_quotation(org_id, quotation_id)
        res = self._supabase.table("quotation_negotiations").select("*").eq("quotation_id", quotation_id).execute()
        return list(res.data or [])

    def respond_negotiation(self, org_id: str, actor_id: str, role: str, negotiation_id: str, payload: NegotiationRespondRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        res = self._supabase.table("quotation_negotiations").select("*").eq("id", negotiation_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation not found.")
        neg = res.data[0]
        if str(neg["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can respond to this negotiation.")
        upd = self._supabase.table("quotation_negotiations").update(
            {"status": payload.status, "supplier_response": payload.supplier_response, "responded_by": actor_id}
        ).eq("id", negotiation_id).execute()
        self._log_event(org_id, actor_id, str(neg["rfq_id"]), "negotiation.responded", {"negotiation_id": negotiation_id, "status": payload.status})
        return upd.data[0]

    # ---------- Shortlist & Award ----------
    def set_shortlist(self, org_id: str, role: str, quotation_id: str, shortlisted: bool) -> dict[str, Any]:
        _check_not_viewer(role)
        q = self.get_quotation(org_id, quotation_id)
        if str(q["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer can shortlist quotations.")
        self._supabase.table("quotations").update({"is_shortlisted": shortlisted}).eq("id", quotation_id).execute()
        return self.get_quotation(org_id, quotation_id)

    def award_rfq(self, org_id: str, actor_id: str, role: str, rfq_id: str, payload: AwardRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        rfq_res = self._supabase.table("rfqs").select("*").eq("id", rfq_id).eq("organization_id", org_id).execute()
        if not rfq_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RFQ not found in your organization.")
        q = self.get_quotation(org_id, payload.quotation_id)
        if str(q["rfq_id"]) != rfq_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quotation does not belong to this RFQ.")
        existing_award = self._supabase.table("quotation_awards").select("id").eq("rfq_id", rfq_id).execute()
        if existing_award.data:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This RFQ has already been awarded.")

        self._supabase.table("quotations").update({"status": "accepted"}).eq("id", payload.quotation_id).execute()
        # Reject other submitted quotations for this RFQ
        all_qs = self._supabase.table("quotations").select("id").eq("rfq_id", rfq_id).execute()
        for other in all_qs.data or []:
            if str(other["id"]) != payload.quotation_id:
                self._supabase.table("quotations").update({"status": "rejected"}).eq("id", str(other["id"])).execute()
        self._supabase.table("rfqs").update({"status": "awarded"}).eq("id", rfq_id).execute()

        award = self._supabase.table("quotation_awards").insert(
            {
                "id": str(uuid.uuid4()),
                "rfq_id": rfq_id,
                "quotation_id": payload.quotation_id,
                "buyer_org_id": org_id,
                "supplier_org_id": str(q["supplier_org_id"]),
                "accepted_snapshot": q,
                "award_note": payload.award_note,
                "awarded_by": actor_id,
            }
        ).execute()
        self._log_event(org_id, actor_id, rfq_id, "rfq.awarded", {"quotation_id": payload.quotation_id})
        return award.data[0]
