"""Service layer for Phase F: Dispatches, Shipments, Tracking, Delivery, POD & Goods Receipts."""

from datetime import date
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.catalog import StockOpRequest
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
from app.services.catalog import CatalogInventoryService

logger = logging.getLogger("tracex.logistics")


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewers cannot modify logistics or goods receipt records.",
        )


def _today_iso() -> str:
    return date.today().isoformat()


class LogisticsService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase
        self._inventory = CatalogInventoryService(supabase)

    def _log_order_event(
        self, po_id: str, org_id: str, actor_id: str, action: str, prev_status: str | None, new_status: str | None, note: str | None = None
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

    def _log_shipment_event(
        self,
        shipment_id: str,
        org_id: str,
        actor_id: str,
        event_type: str,
        description: str,
        event_source: str = "system",
        location_label: str | None = None,
        supporting_document_id: str | None = None,
    ) -> dict[str, Any]:
        return (
            self._supabase.table("shipment_events")
            .insert(
                {
                    "shipment_id": shipment_id,
                    "event_type": event_type,
                    "description": description,
                    "event_source": event_source,
                    "location_label": location_label,
                    "supporting_document_id": supporting_document_id,
                    "reporting_org_id": org_id,
                    "reported_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def _get_dispatch_raw(self, dispatch_id: str) -> dict[str, Any]:
        res = self._supabase.table("dispatches").select("*").eq("id", dispatch_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispatch not found.")
        return res.data[0]

    def _get_shipment_raw(self, shipment_id: str) -> dict[str, Any]:
        res = self._supabase.table("shipments").select("*").eq("id", shipment_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
        return res.data[0]

    def _is_shipment_participant(self, s: dict[str, Any], org_id: str) -> bool:
        return org_id in {str(s["supplier_org_id"]), str(s["buyer_org_id"]), str(s.get("carrier_org_id") or "")}

    # ---------- Dispatches ----------
    def list_dispatches(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("dispatches").select("*").execute()).data or []
        mine = [r for r in rows if org_id in {str(r["supplier_org_id"]), str(r["buyer_org_id"])}]
        mine.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return mine

    def create_dispatch(self, org_id: str, actor_id: str, role: str, payload: DispatchCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        po_res = self._supabase.table("purchase_orders").select("*").eq("id", payload.purchase_order_id).execute()
        if not po_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found.")
        po = po_res.data[0]
        if str(po["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can create dispatches for this order.")

        # Excess dispatch prevention across all non-cancelled dispatches for this PO
        order_items = (
            self._supabase.table("order_items")
            .select("quantity")
            .eq("purchase_order_id", payload.purchase_order_id)
            .execute()
        ).data or []
        ordered_total = sum(float(i.get("quantity") or 0) for i in order_items)

        existing_dispatches = (
            self._supabase.table("dispatches")
            .select("id, status")
            .eq("purchase_order_id", payload.purchase_order_id)
            .execute()
        ).data or []
        already_dispatched = 0.0
        for d in existing_dispatches:
            if d.get("status") != "cancelled":
                d_items = (
                    self._supabase.table("dispatch_items")
                    .select("quantity")
                    .eq("dispatch_id", str(d["id"]))
                    .execute()
                ).data or []
                already_dispatched += sum(float(i.get("quantity") or 0) for i in d_items)

        requested_total = sum(float(i.quantity) for i in payload.items)
        if ordered_total > 0 and already_dispatched + requested_total > ordered_total:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dispatch quantity ({requested_total}) exceeds remaining fulfillable quantity ({ordered_total - already_dispatched}).",
            )

        sup_dispatches = (
            self._supabase.table("dispatches").select("id").eq("supplier_org_id", org_id).execute()
        ).data or []
        ref = f"DSP-{len(sup_dispatches) + 1:04d}"

        dispatch = (
            self._supabase.table("dispatches")
            .insert(
                {
                    "dispatch_reference": ref,
                    "purchase_order_id": payload.purchase_order_id,
                    "sales_order_id": payload.sales_order_id,
                    "production_order_id": payload.production_order_id,
                    "supplier_org_id": org_id,
                    "buyer_org_id": str(po["buyer_org_id"]),
                    "warehouse_id": payload.warehouse_id,
                    "dispatch_date": payload.dispatch_date or _today_iso(),
                    "expected_delivery_date": payload.expected_delivery_date,
                    "packaging_details": payload.packaging_details,
                    "weight_kg": payload.weight_kg,
                    "dimensions": payload.dimensions,
                    "notes": payload.notes,
                    "status": "draft",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        did = str(dispatch["id"])
        for it in payload.items:
            self._supabase.table("dispatch_items").insert(
                {
                    "dispatch_id": did,
                    "product_id": it.product_id,
                    "order_item_id": it.order_item_id,
                    "description": it.description,
                    "quantity": it.quantity,
                    "unit": it.unit,
                }
            ).execute()
        return self.get_dispatch(org_id, did)

    def get_dispatch(self, org_id: str, dispatch_id: str) -> dict[str, Any]:
        d = self._get_dispatch_raw(dispatch_id)
        if org_id not in {str(d["supplier_org_id"]), str(d["buyer_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispatch not found.")
        items = (
            self._supabase.table("dispatch_items").select("*").eq("dispatch_id", dispatch_id).execute()
        ).data or []
        return {**d, "items": items}

    def pack_dispatch(self, org_id: str, actor_id: str, role: str, dispatch_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        d = self._get_dispatch_raw(dispatch_id)
        if str(d["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can pack this dispatch.")
        if d["status"] not in {"draft", "ready_for_dispatch"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dispatch cannot be packed in current status.")
        self._supabase.table("dispatches").update({"status": "packed"}).eq("id", dispatch_id).execute()
        return self.get_dispatch(org_id, dispatch_id)

    def dispatch_order(self, org_id: str, actor_id: str, role: str, dispatch_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        d = self._get_dispatch_raw(dispatch_id)
        if str(d["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can dispatch this record.")
        if d["status"] not in {"draft", "ready_for_dispatch", "packed"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dispatch already sent or cancelled.")
        self._supabase.table("dispatches").update({"status": "dispatched", "dispatch_date": _today_iso()}).eq("id", dispatch_id).execute()

        # Sync Phase D Purchase Order / Sales Order
        po_id = str(d["purchase_order_id"])
        po_res = self._supabase.table("purchase_orders").select("status").eq("id", po_id).execute()
        if po_res.data:
            prev = str(po_res.data[0]["status"])
            self._supabase.table("purchase_orders").update({"status": "dispatched"}).eq("id", po_id).execute()
            so_res = self._supabase.table("sales_orders").select("id").eq("purchase_order_id", po_id).execute()
            if so_res.data:
                self._supabase.table("sales_orders").update({"status": "dispatched"}).eq("id", str(so_res.data[0]["id"])).execute()
            self._log_order_event(po_id, org_id, actor_id, "order.dispatched", prev, "dispatched", d["dispatch_reference"])
        return self.get_dispatch(org_id, dispatch_id)

    # ---------- Shipments & Assignments ----------
    def list_shipments(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("shipments").select("*").execute()).data or []
        mine = [r for r in rows if self._is_shipment_participant(r, org_id)]
        mine.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return mine

    def create_shipment(self, org_id: str, actor_id: str, role: str, payload: ShipmentCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        d = self._get_dispatch_raw(payload.dispatch_id)
        if str(d["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can create a shipment for this dispatch.")
        sup_ships = (self._supabase.table("shipments").select("id").eq("supplier_org_id", org_id).execute()).data or []
        ref = f"SHP-{len(sup_ships) + 1:04d}"
        s = (
            self._supabase.table("shipments")
            .insert(
                {
                    "shipment_reference": ref,
                    "dispatch_id": payload.dispatch_id,
                    "purchase_order_id": str(d["purchase_order_id"]),
                    "supplier_org_id": org_id,
                    "buyer_org_id": str(d["buyer_org_id"]),
                    "transport_mode": payload.transport_mode,
                    "vehicle_number": payload.vehicle_number,
                    "tracking_number": payload.tracking_number,
                    "origin": payload.origin,
                    "destination": payload.destination,
                    "pickup_date": payload.pickup_date,
                    "estimated_delivery_date": payload.estimated_delivery_date,
                    "weight_kg": payload.weight_kg,
                    "package_count": payload.package_count,
                    "shipping_charges": payload.shipping_charges,
                    "status": "created",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        self._log_shipment_event(str(s["id"]), org_id, actor_id, "shipment_created", f"Shipment {ref} created", "system")
        return self.get_shipment(org_id, str(s["id"]))

    def get_shipment(self, org_id: str, shipment_id: str) -> dict[str, Any]:
        s = self._get_shipment_raw(shipment_id)
        if not self._is_shipment_participant(s, org_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
        assignments = (self._supabase.table("shipment_assignments").select("*").eq("shipment_id", shipment_id).execute()).data or []
        events = (self._supabase.table("shipment_events").select("*").eq("shipment_id", shipment_id).execute()).data or []
        events.sort(key=lambda r: str(r.get("created_at") or ""))
        locs = (self._supabase.table("shipment_locations").select("*").eq("shipment_id", shipment_id).execute()).data or []
        locs.sort(key=lambda r: str(r.get("recorded_at") or ""), reverse=True)
        attempts = (self._supabase.table("delivery_attempts").select("*").eq("shipment_id", shipment_id).execute()).data or []
        deliveries = (self._supabase.table("delivery_records").select("*").eq("shipment_id", shipment_id).execute()).data or []
        pods = (self._supabase.table("proof_of_delivery_documents").select("*").eq("shipment_id", shipment_id).execute()).data or []
        return {
            **s,
            "assignments": assignments,
            "events": events,
            "latest_location": locs[0] if locs else None,
            "live_tracking_available": bool(locs),
            "delivery_attempts": attempts,
            "delivery_records": deliveries,
            "proof_of_delivery": pods,
        }

    def assign_shipment(self, org_id: str, actor_id: str, role: str, shipment_id: str, payload: ShipmentAssignRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if str(s["supplier_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the supplier can assign a carrier.")
        self._supabase.table("shipment_assignments").insert(
            {
                "shipment_id": shipment_id,
                "carrier_org_id": payload.carrier_org_id,
                "requested_by_org_id": org_id,
                "status": "pending",
                "requested_by": actor_id,
            }
        ).execute()
        self._supabase.table("shipments").update(
            {"carrier_org_id": payload.carrier_org_id, "status": "assignment_pending"}
        ).eq("id", shipment_id).execute()
        self._log_shipment_event(shipment_id, org_id, actor_id, "assignment_requested", "Carrier assignment requested", "system")
        return self.get_shipment(org_id, shipment_id)

    def accept_assignment(self, org_id: str, actor_id: str, role: str, shipment_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if str(s.get("carrier_org_id") or "") != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the assigned logistics provider can accept.")
        assigns = (
            self._supabase.table("shipment_assignments")
            .select("*")
            .eq("shipment_id", shipment_id)
            .eq("carrier_org_id", org_id)
            .eq("status", "pending")
            .execute()
        ).data or []
        if not assigns:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No pending assignment found.")
        self._supabase.table("shipment_assignments").update({"status": "accepted", "responded_by": actor_id}).eq("id", str(assigns[0]["id"])).execute()
        self._supabase.table("shipments").update({"status": "assigned"}).eq("id", shipment_id).execute()
        self._log_shipment_event(shipment_id, org_id, actor_id, "assignment_accepted", "Carrier accepted assignment", "logistics_provider")
        return self.get_shipment(org_id, shipment_id)

    def reject_assignment(self, org_id: str, actor_id: str, role: str, shipment_id: str, payload: ShipmentRejectRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if str(s.get("carrier_org_id") or "") != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the assigned logistics provider can reject.")
        assigns = (
            self._supabase.table("shipment_assignments")
            .select("*")
            .eq("shipment_id", shipment_id)
            .eq("carrier_org_id", org_id)
            .eq("status", "pending")
            .execute()
        ).data or []
        if not assigns:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No pending assignment found.")
        self._supabase.table("shipment_assignments").update(
            {"status": "rejected", "rejection_reason": payload.reason, "responded_by": actor_id}
        ).eq("id", str(assigns[0]["id"])).execute()
        self._supabase.table("shipments").update({"status": "created", "carrier_org_id": None}).eq("id", shipment_id).execute()
        self._log_shipment_event(shipment_id, org_id, actor_id, "assignment_rejected", payload.reason, "logistics_provider")
        return {"shipment_id": shipment_id, "status": "rejected", "reason": payload.reason}

    # ---------- Tracking & Locations ----------
    def get_tracking(self, org_id: str, shipment_id: str) -> dict[str, Any]:
        detail = self.get_shipment(org_id, shipment_id)
        return {
            "shipment_id": shipment_id,
            "shipment_reference": detail["shipment_reference"],
            "status": detail["status"],
            "tracking_number": detail.get("tracking_number"),
            "live_tracking_available": detail["live_tracking_available"],
            "latest_location": detail["latest_location"],
            "events": detail["events"],
        }

    def add_event(self, org_id: str, actor_id: str, role: str, shipment_id: str, payload: ShipmentEventCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if not self._is_shipment_participant(s, org_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
        ev = self._log_shipment_event(
            shipment_id,
            org_id,
            actor_id,
            payload.event_type,
            payload.description,
            payload.event_source,
            payload.location_label,
            payload.supporting_document_id,
        )
        if payload.event_type in {"picked_up", "in_transit", "delayed", "out_for_delivery"}:
            self._supabase.table("shipments").update({"status": payload.event_type}).eq("id", shipment_id).execute()
            if payload.event_type == "in_transit":
                self._supabase.table("dispatches").update({"status": "in_transit"}).eq("id", str(s["dispatch_id"])).execute()
        return ev

    def add_location(self, org_id: str, actor_id: str, role: str, shipment_id: str, payload: ShipmentLocationCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if not self._is_shipment_participant(s, org_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
        return (
            self._supabase.table("shipment_locations")
            .insert(
                {
                    "shipment_id": shipment_id,
                    "latitude": payload.latitude,
                    "longitude": payload.longitude,
                    "accuracy_meters": payload.accuracy_meters,
                    "source": payload.source,
                    "tracking_provider": payload.tracking_provider,
                    "reporting_org_id": org_id,
                    "reported_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    # ---------- Delivery & Proof of Delivery ----------
    def record_delivery_attempt(self, org_id: str, actor_id: str, role: str, shipment_id: str, payload: DeliveryAttemptCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if not self._is_shipment_participant(s, org_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
        if payload.outcome == "failed" and not (payload.reason or "").strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A failed delivery attempt requires a reason.")
        existing = (self._supabase.table("delivery_attempts").select("id").eq("shipment_id", shipment_id).execute()).data or []
        rec = (
            self._supabase.table("delivery_attempts")
            .insert(
                {
                    "shipment_id": shipment_id,
                    "attempt_number": len(existing) + 1,
                    "outcome": payload.outcome,
                    "reason": payload.reason,
                    "location_label": payload.location_label,
                    "remarks": payload.remarks,
                    "reporting_org_id": org_id,
                    "reported_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        if payload.outcome == "failed":
            self._supabase.table("shipments").update({"status": "delivery_failed"}).eq("id", shipment_id).execute()
            self._log_shipment_event(shipment_id, org_id, actor_id, "delivery_failed", payload.reason or "Delivery failed", "manual", payload.location_label)
        else:
            self._log_shipment_event(shipment_id, org_id, actor_id, "delivery_attempted", payload.remarks or f"Attempt {len(existing)+1}: {payload.outcome}", "manual", payload.location_label)
        return rec

    def complete_delivery(self, org_id: str, actor_id: str, role: str, shipment_id: str, payload: DeliveryCompleteRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if org_id not in {str(s["supplier_org_id"]), str(s.get("carrier_org_id") or "")}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only supplier or assigned carrier can record delivery.")

        d_items = (
            self._supabase.table("dispatch_items").select("quantity").eq("dispatch_id", str(s["dispatch_id"])).execute()
        ).data or []
        dispatched_total = sum(float(i.get("quantity") or 0) for i in d_items)
        prev_deliveries = (
            self._supabase.table("delivery_records").select("delivered_quantity").eq("shipment_id", shipment_id).execute()
        ).data or []
        already_del = sum(float(i.get("delivered_quantity") or 0) for i in prev_deliveries)
        remaining = max(0.0, dispatched_total - (already_del + payload.delivered_quantity))
        is_partial = payload.is_partial or remaining > 0

        rec = (
            self._supabase.table("delivery_records")
            .insert(
                {
                    "shipment_id": shipment_id,
                    "delivery_location": payload.delivery_location,
                    "delivered_quantity": payload.delivered_quantity,
                    "remaining_quantity": remaining,
                    "receiver_name": payload.receiver_name,
                    "receiver_designation": payload.receiver_designation,
                    "delivery_condition": payload.delivery_condition,
                    "remarks": payload.remarks,
                    "is_partial": is_partial,
                    "reporting_org_id": org_id,
                    "recorded_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        new_status = "partially_delivered" if is_partial else "delivered"
        self._supabase.table("shipments").update({"status": new_status, "actual_delivery_date": _today_iso()}).eq("id", shipment_id).execute()
        self._supabase.table("dispatches").update({"status": new_status}).eq("id", str(s["dispatch_id"])).execute()
        self._log_shipment_event(shipment_id, org_id, actor_id, new_status, f"Delivered {payload.delivered_quantity} units", "manual", payload.delivery_location)

        po_id = str(s["purchase_order_id"])
        self._supabase.table("purchase_orders").update({"status": new_status}).eq("id", po_id).execute()
        so_res = self._supabase.table("sales_orders").select("id").eq("purchase_order_id", po_id).execute()
        if so_res.data:
            self._supabase.table("sales_orders").update({"status": new_status}).eq("id", str(so_res.data[0]["id"])).execute()
        self._log_order_event(po_id, org_id, actor_id, f"order.{new_status}", None, new_status, f"Shipment {s['shipment_reference']}")
        return rec

    def add_proof_of_delivery(self, org_id: str, actor_id: str, role: str, shipment_id: str, payload: ProofOfDeliveryCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(shipment_id)
        if not self._is_shipment_participant(s, org_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
        return (
            self._supabase.table("proof_of_delivery_documents")
            .insert(
                {
                    "shipment_id": shipment_id,
                    "document_id": payload.document_id,
                    "doc_type": payload.doc_type,
                    "storage_path": payload.storage_path,
                    "filename": payload.filename,
                    "verification_status": "unverified",  # never auto-verified
                    "uploaded_by_org_id": org_id,
                    "uploaded_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    # ---------- Goods Receipts (buyer-side) ----------
    def list_goods_receipts(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("goods_receipts").select("*").execute()).data or []
        mine = [r for r in rows if org_id in {str(r["buyer_org_id"]), str(r["supplier_org_id"])}]
        mine.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return mine

    def create_goods_receipt(self, org_id: str, actor_id: str, role: str, payload: GoodsReceiptCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        s = self._get_shipment_raw(payload.shipment_id)
        if str(s["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer can record goods receipt.")
        existing = (self._supabase.table("goods_receipts").select("id").eq("buyer_org_id", org_id).execute()).data or []
        ref = f"GRN-{len(existing) + 1:04d}"
        gr = (
            self._supabase.table("goods_receipts")
            .insert(
                {
                    "receipt_reference": ref,
                    "shipment_id": payload.shipment_id,
                    "purchase_order_id": str(s["purchase_order_id"]),
                    "buyer_org_id": org_id,
                    "supplier_org_id": str(s["supplier_org_id"]),
                    "warehouse_id": payload.warehouse_id,
                    "receipt_date": payload.receipt_date or _today_iso(),
                    "status": "draft",
                    "inspection_remarks": payload.inspection_remarks,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        for it in payload.items:
            self._supabase.table("goods_receipt_items").insert(
                {
                    "goods_receipt_id": str(gr["id"]),
                    "product_id": it.product_id,
                    "description": it.description,
                    "received_qty": it.received_qty,
                    "damaged_qty": it.damaged_qty,
                    "missing_qty": it.missing_qty,
                    "excess_qty": it.excess_qty,
                }
            ).execute()
        return self.get_goods_receipt(org_id, str(gr["id"]))

    def get_goods_receipt(self, org_id: str, gr_id: str) -> dict[str, Any]:
        res = self._supabase.table("goods_receipts").select("*").eq("id", gr_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goods receipt not found.")
        gr = res.data[0]
        if org_id not in {str(gr["buyer_org_id"]), str(gr["supplier_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goods receipt not found.")
        items = (self._supabase.table("goods_receipt_items").select("*").eq("goods_receipt_id", gr_id).execute()).data or []
        return {**gr, "items": items}

    def confirm_goods_receipt(self, org_id: str, actor_id: str, role: str, gr_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        gr = self.get_goods_receipt(org_id, gr_id)
        if str(gr["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer can confirm goods receipt.")
        if gr["status"] != "draft":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Goods receipt is already finalized.")

        items = gr.get("items") or []
        has_discrepancy = any(
            float(i.get("damaged_qty") or 0) > 0 or float(i.get("missing_qty") or 0) > 0 or float(i.get("excess_qty") or 0) > 0
            for i in items
        )
        # Integrate ONLY accepted received_qty into buyer inventory (never damaged_qty!)
        if gr.get("warehouse_id"):
            for it in items:
                good_qty = float(it.get("received_qty") or 0)
                if it.get("product_id") and good_qty > 0:
                    self._inventory.receive_stock(
                        org_id,
                        actor_id,
                        role,
                        StockOpRequest(
                            product_id=str(it["product_id"]),
                            warehouse_id=str(gr["warehouse_id"]),
                            quantity=good_qty,
                            reference_note=f"Goods receipt {gr['receipt_reference']}",
                        ),
                    )
        new_status = "received_with_discrepancies" if has_discrepancy else "fully_received"
        self._supabase.table("goods_receipts").update({"status": new_status}).eq("id", gr_id).execute()

        po_id = str(gr["purchase_order_id"])
        self._supabase.table("purchase_orders").update({"status": "goods_received"}).eq("id", po_id).execute()
        so_res = self._supabase.table("sales_orders").select("id").eq("purchase_order_id", po_id).execute()
        if so_res.data:
            self._supabase.table("sales_orders").update({"status": "goods_received"}).eq("id", str(so_res.data[0]["id"])).execute()
        self._log_order_event(po_id, org_id, actor_id, "order.goods_received", None, "goods_received", gr["receipt_reference"])
        return self.get_goods_receipt(org_id, gr_id)

    def reject_goods_receipt(self, org_id: str, actor_id: str, role: str, gr_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        gr = self.get_goods_receipt(org_id, gr_id)
        if str(gr["buyer_org_id"]) != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer can reject goods receipt.")
        if gr["status"] != "draft":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Goods receipt is already finalized.")
        # Rejected goods NEVER enter available inventory
        self._supabase.table("goods_receipts").update({"status": "rejected"}).eq("id", gr_id).execute()
        return self.get_goods_receipt(org_id, gr_id)
