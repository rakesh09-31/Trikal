"""Service layer for Phase D: PO/SO synchronization, state machine, amendments & immutable timeline."""

from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.orders import (
    OrderAcceptRequest,
    OrderAmendmentCreate,
    OrderAmendmentRespond,
    OrderCancelRequest,
    OrderRejectRequest,
)

logger = logging.getLogger("tracex.orders")


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewers cannot modify orders.",
        )


def _strip_private_notes(po: dict[str, Any], viewing_org_id: str) -> dict[str, Any]:
    out = dict(po)
    if str(po["buyer_org_id"]) != viewing_org_id:
        out.pop("buyer_internal_notes", None)
    return out


def _strip_so_private(so: dict[str, Any], viewing_org_id: str) -> dict[str, Any]:
    out = dict(so)
    if str(so["supplier_org_id"]) != viewing_org_id:
        out.pop("supplier_internal_notes", None)
    return out


class OrdersService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _org_names(self) -> dict[str, str]:
        profiles = self._supabase.table("business_profiles").select("organization_id, company_name").execute()
        mapping = {str(p["organization_id"]): str(p["company_name"]) for p in (profiles.data or [])}
        orgs = self._supabase.table("organizations").select("id, name").execute()
        for o in orgs.data or []:
            mapping.setdefault(str(o["id"]), str(o["name"]))
        return mapping

    def _log_event(
        self,
        po_id: str,
        org_id: str,
        actor_id: str,
        action: str,
        prev_status: str | None,
        new_status: str | None,
        note: str | None = None,
    ) -> None:
        self._supabase.table("order_status_events").insert(
            {
                "purchase_order_id": po_id,
                "organization_id": org_id,
                "actor_id": actor_id,
                "action": action,
                "previous_status": prev_status,
                "new_status": new_status,
                "note": note,
            }
        ).execute()

    def _get_po_raw(self, po_id: str) -> dict[str, Any]:
        res = self._supabase.table("purchase_orders").select("*").eq("id", po_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found.")
        return res.data[0]

    def _get_so_by_po(self, po_id: str) -> dict[str, Any] | None:
        res = self._supabase.table("sales_orders").select("*").eq("purchase_order_id", po_id).execute()
        return res.data[0] if res.data else None

    # ---------- Purchase Orders ----------
    def create_po_from_award(self, org_id: str, actor_id: str, role: str, award_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        award_res = self._supabase.table("quotation_awards").select("*").eq("id", award_id).execute()
        if not award_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation award not found.")
        award = award_res.data[0]
        if str(award["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the awarding buyer can create the PO.")

        dup = self._supabase.table("purchase_orders").select("id").eq("award_id", award_id).execute()
        if dup.data:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A Purchase Order already exists for this award.")

        snap = award.get("accepted_snapshot") or {}
        existing_pos = self._supabase.table("purchase_orders").select("id").eq("buyer_org_id", org_id).execute()
        po_number = f"PO-{len(existing_pos.data or []) + 1:04d}"

        res = self._supabase.table("purchase_orders").insert(
            {
                "award_id": award_id,
                "rfq_id": award.get("rfq_id"),
                "quotation_id": award.get("quotation_id"),
                "buyer_org_id": org_id,
                "supplier_org_id": str(award["supplier_org_id"]),
                "po_number": po_number,
                "currency": str(snap.get("currency") or "INR"),
                "subtotal": float(snap.get("subtotal") or 0),
                "discount_amount": float(snap.get("discount_amount") or 0),
                "tax_amount": float(snap.get("tax_amount") or 0),
                "shipping_charges": float(snap.get("shipping_charges") or 0),
                "total_amount": float(snap.get("total_amount") or 0),
                "payment_terms": snap.get("payment_terms"),
                "warranty_terms": snap.get("warranty_terms"),
                "commercial_snapshot": snap,
                "status": "draft",
                "version_number": 1,
                "created_by": actor_id,
            }
        ).execute()
        po = res.data[0]
        po_id = str(po["id"])
        for it in (snap.get("items") or []):
            self._supabase.table("order_items").insert(
                {
                    "purchase_order_id": po_id,
                    "description": str(it.get("description") or "Item"),
                    "quantity": float(it.get("quantity") or 1),
                    "unit": str(it.get("unit") or "pcs"),
                    "unit_price": float(it.get("unit_price") or 0),
                    "tax_rate": float(it.get("tax_rate") or 0),
                    "line_total": float(it.get("line_total") or 0),
                }
            ).execute()
        self._log_event(po_id, org_id, actor_id, "order.created", None, "draft", f"Created from award {award_id}")
        return self.get_po(org_id, po_id)

    def list_pos(self, org_id: str) -> list[dict[str, Any]]:
        res = self._supabase.table("purchase_orders").select("*").eq("buyer_org_id", org_id).execute()
        names = self._org_names()
        rows = sorted(list(res.data or []), key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return [{**r, "supplier_name": names.get(str(r["supplier_org_id"]), "")} for r in rows]

    def get_po(self, org_id: str, po_id: str) -> dict[str, Any]:
        po = self._get_po_raw(po_id)
        if org_id not in {str(po["buyer_org_id"]), str(po["supplier_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found.")
        out = _strip_private_notes(po, org_id)
        names = self._org_names()
        out["buyer_name"] = names.get(str(po["buyer_org_id"]), "")
        out["supplier_name"] = names.get(str(po["supplier_org_id"]), "")
        out["items"] = list((self._supabase.table("order_items").select("*").eq("purchase_order_id", po_id).execute()).data or [])
        so = self._get_so_by_po(po_id)
        out["sales_order"] = _strip_so_private(so, org_id) if so else None
        return out

    def issue_po(self, org_id: str, actor_id: str, role: str, po_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        po = self._get_po_raw(po_id)
        if str(po["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer can issue this PO.")
        if po["status"] != "draft":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft POs can be issued.")

        now_iso = datetime.now(timezone.utc).isoformat()
        self._supabase.table("purchase_orders").update(
            {"status": "awaiting_supplier_confirmation", "issued_at": now_iso}
        ).eq("id", po_id).execute()

        # Create corresponding supplier-side Sales Order if not already present
        if not self._get_so_by_po(po_id):
            sup_sos = self._supabase.table("sales_orders").select("id").eq("supplier_org_id", str(po["supplier_org_id"])).execute()
            so_number = f"SO-{len(sup_sos.data or []) + 1:04d}"
            self._supabase.table("sales_orders").insert(
                {
                    "purchase_order_id": po_id,
                    "buyer_org_id": org_id,
                    "supplier_org_id": str(po["supplier_org_id"]),
                    "so_number": so_number,
                    "status": "awaiting_supplier_confirmation",
                }
            ).execute()

        self._log_event(po_id, org_id, actor_id, "order.issued", "draft", "awaiting_supplier_confirmation")
        return self.get_po(org_id, po_id)

    def cancel_po(self, org_id: str, actor_id: str, role: str, po_id: str, payload: OrderCancelRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        po = self._get_po_raw(po_id)
        if str(po["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer can cancel this PO.")
        if po["status"] in {"completed", "cancelled", "delivered", "goods_received"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Cannot cancel order in status '{po['status']}'.")
        prev = str(po["status"])
        self._supabase.table("purchase_orders").update({"status": "cancelled"}).eq("id", po_id).execute()
        so = self._get_so_by_po(po_id)
        if so:
            self._supabase.table("sales_orders").update({"status": "cancelled"}).eq("id", str(so["id"])).execute()
        self._log_event(po_id, org_id, actor_id, "order.cancelled", prev, "cancelled", payload.reason)
        return self.get_po(org_id, po_id)

    # ---------- Sales Orders ----------
    def list_sos(self, org_id: str) -> list[dict[str, Any]]:
        res = self._supabase.table("sales_orders").select("*").eq("supplier_org_id", org_id).execute()
        names = self._org_names()
        rows = sorted(list(res.data or []), key=lambda r: str(r.get("created_at") or ""), reverse=True)
        out: list[dict[str, Any]] = []
        for r in rows:
            po = self._get_po_raw(str(r["purchase_order_id"]))
            out.append({
                **r,
                "po_number": po["po_number"],
                "total_amount": po["total_amount"],
                "currency": po["currency"],
                "buyer_name": names.get(str(r["buyer_org_id"]), ""),
            })
        return out

    def get_so(self, org_id: str, so_id: str) -> dict[str, Any]:
        res = self._supabase.table("sales_orders").select("*").eq("id", so_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sales order not found.")
        so = res.data[0]
        if org_id not in {str(so["buyer_org_id"]), str(so["supplier_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sales order not found.")
        out = _strip_so_private(so, org_id)
        out["purchase_order"] = self.get_po(org_id, str(so["purchase_order_id"]))
        return out

    def accept_so(self, org_id: str, actor_id: str, role: str, so_id: str, payload: OrderAcceptRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        so = self.get_so(org_id, so_id)
        if str(so["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can accept this order.")
        if so["status"] not in {"awaiting_supplier_confirmation", "issued"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order is not awaiting supplier confirmation.")
        now_iso = datetime.now(timezone.utc).isoformat()
        po_id = str(so["purchase_order_id"])
        self._supabase.table("sales_orders").update(
            {
                "status": "accepted",
                "confirmed_delivery_date": payload.confirmed_delivery_date,
                "supplier_remarks": payload.supplier_remarks,
                "accepted_at": now_iso,
            }
        ).eq("id", so_id).execute()
        self._supabase.table("purchase_orders").update({"status": "accepted"}).eq("id", po_id).execute()
        self._log_event(po_id, org_id, actor_id, "order.accepted", so["status"], "accepted", payload.supplier_remarks)
        return self.get_so(org_id, so_id)

    def reject_so(self, org_id: str, actor_id: str, role: str, so_id: str, payload: OrderRejectRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        so = self.get_so(org_id, so_id)
        if str(so["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can reject this order.")
        if so["status"] not in {"awaiting_supplier_confirmation", "issued"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order cannot be rejected in its current status.")
        po_id = str(so["purchase_order_id"])
        self._supabase.table("sales_orders").update({"status": "rejected", "rejection_reason": payload.reason}).eq("id", so_id).execute()
        self._supabase.table("purchase_orders").update({"status": "rejected"}).eq("id", po_id).execute()
        self._log_event(po_id, org_id, actor_id, "order.rejected", so["status"], "rejected", payload.reason)
        return self.get_so(org_id, so_id)

    # ---------- Amendments ----------
    def request_amendment(self, org_id: str, actor_id: str, role: str, po_id: str, payload: OrderAmendmentCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        po = self._get_po_raw(po_id)
        if org_id not in {str(po["buyer_org_id"]), str(po["supplier_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
        approving_org = str(po["supplier_org_id"]) if org_id == str(po["buyer_org_id"]) else str(po["buyer_org_id"])
        new_ver = int(po.get("version_number") or 1) + 1
        res = self._supabase.table("order_amendments").insert(
            {
                "purchase_order_id": po_id,
                "version_number": new_ver,
                "requesting_org_id": org_id,
                "approving_org_id": approving_org,
                "reason": payload.reason,
                "proposed_changes": payload.proposed_changes,
                "status": "pending",
                "requested_by": actor_id,
            }
        ).execute()
        self._supabase.table("purchase_orders").update({"status": "amendment_requested"}).eq("id", po_id).execute()
        so = self._get_so_by_po(po_id)
        if so:
            self._supabase.table("sales_orders").update({"status": "amendment_requested"}).eq("id", str(so["id"])).execute()
        self._log_event(po_id, org_id, actor_id, "order.amendment_requested", po["status"], "amendment_requested", payload.reason)
        return res.data[0]

    def list_amendments(self, org_id: str, po_id: str) -> list[dict[str, Any]]:
        self.get_po(org_id, po_id)
        return list((self._supabase.table("order_amendments").select("*").eq("purchase_order_id", po_id).execute()).data or [])

    def respond_amendment(self, org_id: str, actor_id: str, role: str, amendment_id: str, approve: bool, payload: OrderAmendmentRespond) -> dict[str, Any]:
        _check_not_viewer(role)
        res = self._supabase.table("order_amendments").select("*").eq("id", amendment_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Amendment not found.")
        amend = res.data[0]
        if str(amend["approving_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the counterparty can approve or reject this amendment.")
        if amend["status"] != "pending":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Amendment has already been decided.")

        po_id = str(amend["purchase_order_id"])
        new_status = "approved" if approve else "rejected"
        self._supabase.table("order_amendments").update(
            {"status": new_status, "response_note": payload.note, "responded_by": actor_id}
        ).eq("id", amendment_id).execute()

        po_updates: dict[str, Any] = {"status": "confirmed" if approve else "awaiting_supplier_confirmation"}
        if approve:
            po_updates["version_number"] = amend["version_number"]
            for k in ("delivery_date", "delivery_location", "payment_terms", "total_amount"):
                if k in (amend.get("proposed_changes") or {}):
                    po_updates[k] = amend["proposed_changes"][k]
        self._supabase.table("purchase_orders").update(po_updates).eq("id", po_id).execute()
        so = self._get_so_by_po(po_id)
        if so:
            self._supabase.table("sales_orders").update({"status": po_updates["status"]}).eq("id", str(so["id"])).execute()

        self._log_event(po_id, org_id, actor_id, f"order.amendment_{new_status}", "amendment_requested", po_updates["status"], payload.note)
        return (self._supabase.table("order_amendments").select("*").eq("id", amendment_id).execute()).data[0]

    def get_timeline(self, org_id: str, po_id: str) -> list[dict[str, Any]]:
        self.get_po(org_id, po_id)
        rows = list((self._supabase.table("order_status_events").select("*").eq("purchase_order_id", po_id).execute()).data or [])
        rows.sort(key=lambda r: str(r.get("created_at") or ""))
        return rows
