"""Service layer for Phase E: Production Orders, BOMs, MRP, Stages, Batches, QC Handoff & Procurement."""

from datetime import date, datetime, timezone
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.catalog import StockOpRequest
from app.schemas.production import (
    BomCreate,
    BomVersionCreate,
    MaterialStockActionRequest,
    ProcurementRejectRequest,
    ProcurementRequestCreate,
    ProductionBatchCreate,
    ProductionCompleteRequest,
    ProductionHoldRequest,
    ProductionOrderCreate,
    ProductionScheduleRequest,
    ProductionStageCreate,
    ProductionStageUpdate,
    QualityHandoffCreate,
)
from app.services.catalog import CatalogInventoryService

logger = logging.getLogger("tracex.production")

APPROVE_ROLES = {"owner", "admin", "procurement_manager", "operations_manager", "finance_manager"}


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewers cannot modify production or procurement records.",
        )


def _today_iso() -> str:
    return date.today().isoformat()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProductionService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase
        self._inventory = CatalogInventoryService(supabase)

    def _log_event(
        self,
        org_id: str,
        po_id: str,
        actor_id: str,
        action: str,
        prev_status: str | None = None,
        new_status: str | None = None,
        note: str | None = None,
        stage_id: str | None = None,
    ) -> None:
        self._supabase.table("production_stage_events").insert(
            {
                "organization_id": org_id,
                "production_order_id": po_id,
                "stage_id": stage_id,
                "actor_id": actor_id,
                "action": action,
                "previous_status": prev_status,
                "new_status": new_status,
                "note": note,
            }
        ).execute()

    def _get_order_raw(self, org_id: str, order_id: str) -> dict[str, Any]:
        res = (
            self._supabase.table("production_orders")
            .select("*")
            .eq("id", order_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production order not found.")
        return res.data[0]

    def _product_names(self, org_id: str) -> dict[str, str]:
        res = self._supabase.table("products").select("id, name").eq("organization_id", org_id).execute()
        return {str(r["id"]): str(r["name"]) for r in (res.data or [])}

    # ---------- BOM ----------
    def list_boms(self, org_id: str) -> list[dict[str, Any]]:
        boms = (
            self._supabase.table("bills_of_materials")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        pnames = self._product_names(org_id)
        out: list[dict[str, Any]] = []
        for b in sorted(boms, key=lambda r: str(r.get("created_at") or ""), reverse=True):
            versions = (
                self._supabase.table("bom_versions")
                .select("*")
                .eq("bom_id", str(b["id"]))
                .execute()
            ).data or []
            out.append(
                {
                    **b,
                    "product_name": pnames.get(str(b["product_id"]), "Product"),
                    "version_count": len(versions),
                    "latest_version_id": str(sorted(versions, key=lambda v: int(v.get("version_number") or 0))[-1]["id"])
                    if versions
                    else None,
                }
            )
        return out

    def create_bom(self, org_id: str, actor_id: str, role: str, payload: BomCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = (
            self._supabase.table("bills_of_materials")
            .select("id")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        code = (payload.bom_code or f"BOM-{len(existing) + 1:04d}").strip().upper()
        bom = (
            self._supabase.table("bills_of_materials")
            .insert(
                {
                    "organization_id": org_id,
                    "product_id": payload.product_id,
                    "bom_code": code,
                    "name": payload.name.strip(),
                    "description": payload.description,
                    "status": "active",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        ver = self._insert_bom_version(org_id, str(bom["id"]), 1, actor_id, payload.notes, payload.components)
        return {**bom, "versions": [ver]}

    def _insert_bom_version(
        self,
        org_id: str,
        bom_id: str,
        version_number: int,
        actor_id: str,
        notes: str | None,
        components: list[Any],
    ) -> dict[str, Any]:
        ver = (
            self._supabase.table("bom_versions")
            .insert(
                {
                    "bom_id": bom_id,
                    "organization_id": org_id,
                    "version_number": version_number,
                    "notes": notes,
                    "is_locked": False,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        comps: list[dict[str, Any]] = []
        for c in components:
            rec = (
                self._supabase.table("bom_components")
                .insert(
                    {
                        "bom_version_id": str(ver["id"]),
                        "organization_id": org_id,
                        "material_product_id": c.material_product_id,
                        "quantity_per_unit": c.quantity_per_unit,
                        "unit": c.unit,
                        "wastage_percent": c.wastage_percent,
                        "specifications": c.specifications,
                        "alternative_material_id": c.alternative_material_id,
                    }
                )
                .execute()
            ).data[0]
            comps.append(rec)
        return {**ver, "components": comps}

    def get_bom(self, org_id: str, bom_id: str) -> dict[str, Any]:
        res = (
            self._supabase.table("bills_of_materials")
            .select("*")
            .eq("id", bom_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="BOM not found.")
        bom = res.data[0]
        pnames = self._product_names(org_id)
        versions = (
            self._supabase.table("bom_versions")
            .select("*")
            .eq("bom_id", bom_id)
            .execute()
        ).data or []
        enriched_versions: list[dict[str, Any]] = []
        for v in sorted(versions, key=lambda r: int(r.get("version_number") or 0), reverse=True):
            comps = (
                self._supabase.table("bom_components")
                .select("*")
                .eq("bom_version_id", str(v["id"]))
                .execute()
            ).data or []
            enriched_versions.append(
                {
                    **v,
                    "components": [
                        {**c, "material_name": pnames.get(str(c["material_product_id"]), "Material")}
                        for c in comps
                    ],
                }
            )
        return {**bom, "product_name": pnames.get(str(bom["product_id"]), "Product"), "versions": enriched_versions}

    def add_bom_version(
        self,
        org_id: str,
        actor_id: str,
        role: str,
        bom_id: str,
        payload: BomVersionCreate,
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        bom = self.get_bom(org_id, bom_id)
        existing_versions = bom.get("versions") or []
        next_num = max((int(v.get("version_number") or 0) for v in existing_versions), default=0) + 1
        return self._insert_bom_version(org_id, bom_id, next_num, actor_id, payload.notes, payload.components)

    # ---------- Production Orders & Summary ----------
    def get_dashboard_summary(self, org_id: str) -> dict[str, Any]:
        orders = (
            self._supabase.table("production_orders")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        today = _today_iso()
        delayed = sum(
            1
            for o in orders
            if o.get("expected_completion_date")
            and str(o["expected_completion_date"]) < today
            and o.get("status") not in {"completed", "cancelled"}
        )
        mrp = (
            self._supabase.table("material_requirements")
            .select("shortage_qty")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        shortages = sum(1 for m in mrp if float(m.get("shortage_qty") or 0) > 0)
        return {
            "total_orders": len(orders),
            "planned_orders": sum(1 for o in orders if o.get("status") in {"planned", "scheduled", "materials_pending", "ready"}),
            "active_orders": sum(1 for o in orders if o.get("status") in {"in_progress", "quality_inspection"}),
            "delayed_orders": delayed,
            "completed_orders": sum(1 for o in orders if o.get("status") == "completed"),
            "on_hold_orders": sum(1 for o in orders if o.get("status") == "on_hold"),
            "material_shortages": shortages,
        }

    def list_orders(self, org_id: str) -> list[dict[str, Any]]:
        rows = (
            self._supabase.table("production_orders")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        pnames = self._product_names(org_id)
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return [{**r, "product_name": pnames.get(str(r["product_id"]), "Product")} for r in rows]

    def create_order(
        self,
        org_id: str,
        actor_id: str,
        role: str,
        payload: ProductionOrderCreate,
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        if payload.sales_order_id:
            so_res = (
                self._supabase.table("sales_orders")
                .select("*")
                .eq("id", payload.sales_order_id)
                .eq("supplier_org_id", org_id)
                .execute()
            )
            if not so_res.data:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sales order not found.")
            so = so_res.data[0]
            if so.get("status") not in {"accepted", "confirmed", "in_production", "in_procurement"}:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Sales order must be accepted before starting production (current: '{so.get('status')}').",
                )

        if payload.bom_version_id:
            bv_res = (
                self._supabase.table("bom_versions")
                .select("*")
                .eq("id", payload.bom_version_id)
                .eq("organization_id", org_id)
                .execute()
            )
            if not bv_res.data:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="BOM version not found.")
            # Lock BOM version once used in a production order
            self._supabase.table("bom_versions").update({"is_locked": True}).eq("id", payload.bom_version_id).execute()

        existing = (
            self._supabase.table("production_orders")
            .select("id")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        prod_num = f"PR-{len(existing) + 1:04d}"

        order = (
            self._supabase.table("production_orders")
            .insert(
                {
                    "organization_id": org_id,
                    "production_number": prod_num,
                    "sales_order_id": payload.sales_order_id,
                    "purchase_order_id": payload.purchase_order_id,
                    "customer_org_id": payload.customer_org_id,
                    "product_id": payload.product_id,
                    "bom_version_id": payload.bom_version_id,
                    "warehouse_id": payload.warehouse_id,
                    "required_quantity": payload.required_quantity,
                    "completed_quantity": 0,
                    "rejected_quantity": 0,
                    "specifications": payload.specifications,
                    "priority": payload.priority,
                    "planned_start_date": payload.planned_start_date,
                    "expected_completion_date": payload.expected_completion_date,
                    "production_location": payload.production_location,
                    "status": "planned",
                    "notes": payload.notes,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        oid = str(order["id"])
        self._log_event(org_id, oid, actor_id, "production.created", None, "planned", f"Created {prod_num}")
        if payload.bom_version_id:
            self._recalculate_mrp(org_id, oid, payload.bom_version_id, payload.required_quantity)
        return self.get_order(org_id, oid)

    def _recalculate_mrp(self, org_id: str, order_id: str, bom_version_id: str, required_qty: float) -> list[dict[str, Any]]:
        comps = (
            self._supabase.table("bom_components")
            .select("*")
            .eq("bom_version_id", bom_version_id)
            .execute()
        ).data or []
        balances = (
            self._supabase.table("inventory_balances")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        avail_by_prod: dict[str, float] = {}
        res_by_prod: dict[str, float] = {}
        for b in balances:
            pid = str(b["product_id"])
            avail_by_prod[pid] = avail_by_prod.get(pid, 0.0) + float(b.get("available_qty") or 0)
            res_by_prod[pid] = res_by_prod.get(pid, 0.0) + float(b.get("reserved_qty") or 0)

        out: list[dict[str, Any]] = []
        for c in comps:
            mid = str(c["material_product_id"])
            wastage = float(c.get("wastage_percent") or 0)
            needed = round(required_qty * float(c.get("quantity_per_unit") or 0) * (1 + wastage / 100.0), 4)
            avail = avail_by_prod.get(mid, 0.0)
            reserved = res_by_prod.get(mid, 0.0)
            shortage = round(max(0.0, needed - (avail + reserved)), 4)

            existing = (
                self._supabase.table("material_requirements")
                .select("*")
                .eq("production_order_id", order_id)
                .eq("material_product_id", mid)
                .execute()
            ).data or []
            if existing:
                row = (
                    self._supabase.table("material_requirements")
                    .update(
                        {
                            "required_qty": needed,
                            "available_qty": avail,
                            "reserved_qty": reserved,
                            "shortage_qty": shortage,
                        }
                    )
                    .eq("id", str(existing[0]["id"]))
                    .execute()
                ).data[0]
            else:
                row = (
                    self._supabase.table("material_requirements")
                    .insert(
                        {
                            "organization_id": org_id,
                            "production_order_id": order_id,
                            "material_product_id": mid,
                            "required_qty": needed,
                            "available_qty": avail,
                            "reserved_qty": reserved,
                            "consumed_qty": 0,
                            "shortage_qty": shortage,
                            "unit": str(c.get("unit") or "pcs"),
                        }
                    )
                    .execute()
                ).data[0]
            out.append(row)
        return out

    def get_order(self, org_id: str, order_id: str) -> dict[str, Any]:
        order = self._get_order_raw(org_id, order_id)
        pnames = self._product_names(org_id)
        stages = (
            self._supabase.table("production_stages")
            .select("*")
            .eq("production_order_id", order_id)
            .execute()
        ).data or []
        stages.sort(key=lambda r: int(r.get("sequence_order") or 0))
        batches = (
            self._supabase.table("production_batches")
            .select("*")
            .eq("production_order_id", order_id)
            .execute()
        ).data or []
        events = (
            self._supabase.table("production_stage_events")
            .select("*")
            .eq("production_order_id", order_id)
            .execute()
        ).data or []
        events.sort(key=lambda r: str(r.get("created_at") or ""))
        handoffs = (
            self._supabase.table("production_quality_handoffs")
            .select("*")
            .eq("production_order_id", order_id)
            .execute()
        ).data or []
        return {
            **order,
            "product_name": pnames.get(str(order["product_id"]), "Product"),
            "stages": stages,
            "batches": batches,
            "events": events,
            "quality_handoffs": handoffs,
        }

    def schedule_order(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: ProductionScheduleRequest
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        order = self._get_order_raw(org_id, order_id)
        if order["status"] not in {"planned", "materials_pending", "ready", "on_hold"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot schedule order in status '{order['status']}'.",
            )
        self._supabase.table("production_orders").update(
            {
                "status": "scheduled",
                "planned_start_date": payload.planned_start_date,
                "expected_completion_date": payload.expected_completion_date,
                "production_location": payload.production_location or order.get("production_location"),
            }
        ).eq("id", order_id).execute()
        self._log_event(org_id, order_id, actor_id, "production.scheduled", order["status"], "scheduled")
        return self.get_order(org_id, order_id)

    def start_order(self, org_id: str, actor_id: str, role: str, order_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        order = self._get_order_raw(org_id, order_id)
        if order["status"] not in {"planned", "scheduled", "ready", "on_hold"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot start order in status '{order['status']}'.",
            )
        self._supabase.table("production_orders").update(
            {"status": "in_progress", "actual_start_date": order.get("actual_start_date") or _today_iso()}
        ).eq("id", order_id).execute()
        self._log_event(org_id, order_id, actor_id, "production.started", order["status"], "in_progress")
        return self.get_order(org_id, order_id)

    def hold_order(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: ProductionHoldRequest
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        order = self._get_order_raw(org_id, order_id)
        if order["status"] in {"completed", "cancelled"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot place order on hold in status '{order['status']}'.",
            )
        self._supabase.table("production_orders").update({"status": "on_hold"}).eq("id", order_id).execute()
        self._log_event(org_id, order_id, actor_id, "production.on_hold", order["status"], "on_hold", payload.reason)
        return self.get_order(org_id, order_id)

    def complete_order(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: ProductionCompleteRequest
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        order = self._get_order_raw(org_id, order_id)
        if order["status"] not in {"in_progress", "quality_inspection"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Only active orders can be completed (current: '{order['status']}').",
            )
        produced = float(payload.completed_quantity or order.get("required_quantity") or 0)
        wh_id = payload.warehouse_id or order.get("warehouse_id")
        if wh_id and produced > 0:
            self._inventory.receive_stock(
                org_id,
                actor_id,
                role,
                StockOpRequest(
                    product_id=str(order["product_id"]),
                    warehouse_id=str(wh_id),
                    quantity=produced,
                    reference_note=f"Production output for {order['production_number']}",
                ),
            )
            self._supabase.table("production_output_records").insert(
                {
                    "organization_id": org_id,
                    "production_order_id": order_id,
                    "product_id": str(order["product_id"]),
                    "warehouse_id": str(wh_id),
                    "quantity_produced": produced,
                    "quantity_rejected": payload.rejected_quantity,
                    "note": payload.note,
                    "actor_id": actor_id,
                }
            ).execute()
        self._supabase.table("production_orders").update(
            {
                "status": "completed",
                "completed_quantity": produced,
                "rejected_quantity": payload.rejected_quantity,
                "actual_completion_date": _today_iso(),
            }
        ).eq("id", order_id).execute()
        self._log_event(org_id, order_id, actor_id, "production.completed", order["status"], "completed", payload.note)
        return self.get_order(org_id, order_id)

    # ---------- MRP & Material Stock Actions ----------
    def get_materials(self, org_id: str, order_id: str) -> list[dict[str, Any]]:
        order = self._get_order_raw(org_id, order_id)
        if order.get("bom_version_id"):
            self._recalculate_mrp(org_id, order_id, str(order["bom_version_id"]), float(order["required_quantity"]))
        rows = (
            self._supabase.table("material_requirements")
            .select("*")
            .eq("production_order_id", order_id)
            .execute()
        ).data or []
        pnames = self._product_names(org_id)
        return [{**r, "material_name": pnames.get(str(r["material_product_id"]), "Material")} for r in rows]

    def reserve_material(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: MaterialStockActionRequest
    ) -> dict[str, Any]:
        order = self._get_order_raw(org_id, order_id)
        res = self._inventory.reserve_stock(
            org_id,
            actor_id,
            role,
            StockOpRequest(
                product_id=payload.material_product_id,
                warehouse_id=payload.warehouse_id,
                quantity=payload.quantity,
                reference_note=payload.note or f"Reserved for {order['production_number']}",
            ),
        )
        self._log_event(org_id, order_id, actor_id, "material.reserved", None, None, f"Reserved {payload.quantity}")
        return res

    def release_material(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: MaterialStockActionRequest
    ) -> dict[str, Any]:
        order = self._get_order_raw(org_id, order_id)
        res = self._inventory.release_stock(
            org_id,
            actor_id,
            role,
            StockOpRequest(
                product_id=payload.material_product_id,
                warehouse_id=payload.warehouse_id,
                quantity=payload.quantity,
                reference_note=payload.note or f"Released from {order['production_number']}",
            ),
        )
        self._log_event(org_id, order_id, actor_id, "material.released", None, None, f"Released {payload.quantity}")
        return res

    def consume_material(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: MaterialStockActionRequest
    ) -> dict[str, Any]:
        order = self._get_order_raw(org_id, order_id)
        res = self._inventory.dispatch_stock(
            org_id,
            actor_id,
            role,
            StockOpRequest(
                product_id=payload.material_product_id,
                warehouse_id=payload.warehouse_id,
                quantity=payload.quantity,
                reference_note=payload.note or f"Consumed by {order['production_number']}",
            ),
        )
        self._supabase.table("material_consumption").insert(
            {
                "organization_id": org_id,
                "production_order_id": order_id,
                "batch_id": payload.batch_id,
                "material_product_id": payload.material_product_id,
                "warehouse_id": payload.warehouse_id,
                "quantity": payload.quantity,
                "record_type": "consume",
                "note": payload.note,
                "actor_id": actor_id,
            }
        ).execute()
        existing_mrp = (
            self._supabase.table("material_requirements")
            .select("*")
            .eq("production_order_id", order_id)
            .eq("material_product_id", payload.material_product_id)
            .execute()
        ).data or []
        if existing_mrp:
            prev_c = float(existing_mrp[0].get("consumed_qty") or 0)
            self._supabase.table("material_requirements").update(
                {"consumed_qty": prev_c + payload.quantity}
            ).eq("id", str(existing_mrp[0]["id"])).execute()
        self._log_event(org_id, order_id, actor_id, "material.consumed", None, None, f"Consumed {payload.quantity}")
        return res

    # ---------- Stages & Batches ----------
    def list_stages(self, org_id: str, order_id: str) -> list[dict[str, Any]]:
        self._get_order_raw(org_id, order_id)
        rows = (
            self._supabase.table("production_stages")
            .select("*")
            .eq("production_order_id", order_id)
            .execute()
        ).data or []
        rows.sort(key=lambda r: int(r.get("sequence_order") or 0))
        return rows

    def create_stage(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: ProductionStageCreate
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        self._get_order_raw(org_id, order_id)
        rec = (
            self._supabase.table("production_stages")
            .insert(
                {
                    "organization_id": org_id,
                    "production_order_id": order_id,
                    "stage_name": payload.stage_name.strip(),
                    "sequence_order": payload.sequence_order,
                    "assigned_team": payload.assigned_team,
                    "planned_start": payload.planned_start,
                    "planned_completion": payload.planned_completion,
                    "status": "pending",
                    "quantity_processed": 0,
                    "quantity_rejected": 0,
                    "notes": payload.notes,
                }
            )
            .execute()
        ).data[0]
        self._log_event(org_id, order_id, actor_id, "stage.created", None, "pending", payload.stage_name, str(rec["id"]))
        return rec

    def update_stage(
        self, org_id: str, actor_id: str, role: str, stage_id: str, payload: ProductionStageUpdate
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        res = (
            self._supabase.table("production_stages")
            .select("*")
            .eq("id", stage_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production stage not found.")
        stage = res.data[0]
        updates: dict[str, Any] = {}
        if payload.status is not None:
            updates["status"] = payload.status
            if payload.status == "in_progress" and not stage.get("actual_start"):
                updates["actual_start"] = _now_iso()
            if payload.status == "completed":
                updates["actual_completion"] = _now_iso()
        if payload.quantity_processed is not None:
            updates["quantity_processed"] = payload.quantity_processed
        if payload.quantity_rejected is not None:
            updates["quantity_rejected"] = payload.quantity_rejected
        if payload.assigned_team is not None:
            updates["assigned_team"] = payload.assigned_team
        if payload.notes is not None:
            updates["notes"] = payload.notes
        upd = (
            self._supabase.table("production_stages")
            .update(updates)
            .eq("id", stage_id)
            .execute()
        ).data[0]
        self._log_event(
            org_id,
            str(stage["production_order_id"]),
            actor_id,
            "stage.updated",
            stage.get("status"),
            updates.get("status", stage.get("status")),
            payload.notes,
            stage_id,
        )
        return upd

    def list_batches(self, org_id: str) -> list[dict[str, Any]]:
        rows = (
            self._supabase.table("production_batches")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        pnames = self._product_names(org_id)
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return [{**r, "product_name": pnames.get(str(r["product_id"]), "Product")} for r in rows]

    def create_batch(
        self, org_id: str, actor_id: str, role: str, payload: ProductionBatchCreate
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        order = self._get_order_raw(org_id, payload.production_order_id)
        existing = (
            self._supabase.table("production_batches")
            .select("id")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        bnum = (payload.batch_number or f"BAT-{len(existing) + 1:04d}").strip().upper()
        rec = (
            self._supabase.table("production_batches")
            .insert(
                {
                    "organization_id": org_id,
                    "production_order_id": payload.production_order_id,
                    "batch_number": bnum,
                    "product_id": str(order["product_id"]),
                    "planned_quantity": payload.planned_quantity,
                    "actual_quantity": 0,
                    "start_date": payload.start_date,
                    "assigned_team": payload.assigned_team,
                    "status": "planned",
                    "quality_status": "pending",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        self._log_event(org_id, payload.production_order_id, actor_id, "batch.created", None, "planned", bnum)
        return rec

    def create_quality_handoff(
        self, org_id: str, actor_id: str, role: str, order_id: str, payload: QualityHandoffCreate
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        self._get_order_raw(org_id, order_id)
        existing = (
            self._supabase.table("production_quality_handoffs")
            .select("id")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        ref = f"QC-{len(existing) + 1:04d}"
        rec = (
            self._supabase.table("production_quality_handoffs")
            .insert(
                {
                    "organization_id": org_id,
                    "production_order_id": order_id,
                    "batch_id": payload.batch_id,
                    "inspection_reference": ref,
                    "status": "requested",
                    "quantity_submitted": payload.quantity_submitted,
                    "quantity_accepted": 0,
                    "quantity_rejected": 0,
                    "remarks": payload.remarks,
                    "requested_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        if payload.batch_id:
            self._supabase.table("production_batches").update(
                {"quality_status": "inspection_requested"}
            ).eq("id", payload.batch_id).eq("organization_id", org_id).execute()
        self._log_event(org_id, order_id, actor_id, "quality.handoff_requested", None, "requested", ref)
        return rec

    # ---------- Internal Procurement Requests ----------
    def list_procurement_requests(self, org_id: str) -> list[dict[str, Any]]:
        rows = (
            self._supabase.table("procurement_requests")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows

    def create_procurement_request(
        self, org_id: str, actor_id: str, role: str, payload: ProcurementRequestCreate
    ) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = (
            self._supabase.table("procurement_requests")
            .select("id")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        ref = f"PREQ-{len(existing) + 1:04d}"
        req = (
            self._supabase.table("procurement_requests")
            .insert(
                {
                    "organization_id": org_id,
                    "request_reference": ref,
                    "request_type": payload.request_type,
                    "department": payload.department,
                    "production_order_id": payload.production_order_id,
                    "required_date": payload.required_date,
                    "priority": payload.priority,
                    "justification": payload.justification,
                    "status": "draft",
                    "requested_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        items: list[dict[str, Any]] = []
        for it in payload.items:
            items.append(
                (
                    self._supabase.table("procurement_request_items")
                    .insert(
                        {
                            "procurement_request_id": str(req["id"]),
                            "product_id": it.product_id,
                            "description": it.description,
                            "quantity": it.quantity,
                            "unit": it.unit,
                            "specifications": it.specifications,
                        }
                    )
                    .execute()
                ).data[0]
            )
        return {**req, "items": items}

    def get_procurement_request(self, org_id: str, req_id: str) -> dict[str, Any]:
        res = (
            self._supabase.table("procurement_requests")
            .select("*")
            .eq("id", req_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procurement request not found.")
        items = (
            self._supabase.table("procurement_request_items")
            .select("*")
            .eq("procurement_request_id", req_id)
            .execute()
        ).data or []
        return {**res.data[0], "items": items}

    def submit_procurement_request(self, org_id: str, actor_id: str, role: str, req_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        req = self.get_procurement_request(org_id, req_id)
        if req["status"] != "draft":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft requests can be submitted.")
        self._supabase.table("procurement_requests").update({"status": "submitted"}).eq("id", req_id).execute()
        return self.get_procurement_request(org_id, req_id)

    def approve_procurement_request(self, org_id: str, actor_id: str, role: str, req_id: str) -> dict[str, Any]:
        if role not in APPROVE_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role to approve procurement requests.",
            )
        req = self.get_procurement_request(org_id, req_id)
        if req["status"] not in {"submitted", "under_review"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only submitted requests can be approved.",
            )
        self._supabase.table("procurement_requests").update(
            {"status": "approved", "approved_by": actor_id}
        ).eq("id", req_id).execute()
        return self.get_procurement_request(org_id, req_id)

    def reject_procurement_request(
        self, org_id: str, actor_id: str, role: str, req_id: str, payload: ProcurementRejectRequest
    ) -> dict[str, Any]:
        if role not in APPROVE_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role to reject procurement requests.",
            )
        req = self.get_procurement_request(org_id, req_id)
        if req["status"] not in {"submitted", "under_review"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only submitted requests can be rejected.",
            )
        self._supabase.table("procurement_requests").update(
            {"status": "rejected", "rejection_reason": payload.reason, "approved_by": actor_id}
        ).eq("id", req_id).execute()
        return self.get_procurement_request(org_id, req_id)
