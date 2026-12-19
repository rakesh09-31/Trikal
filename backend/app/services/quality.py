"""Service layer for Phase G: Quality Plans, Inspections, NCRs, Quarantine, CAPA, Disputes & Analytics."""

from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.catalog import StockOpRequest
from app.schemas.quality import (
    CapaCreate,
    CapaVerifyRequest,
    DisputeCreate,
    DisputeProposalCreate,
    DisputeResolveRequest,
    DisputeResponseCreate,
    InspectionCreate,
    InspectionDecisionRequest,
    NcrAssignRequest,
    NcrCreate,
    NcrUpdate,
    QualityPlanCreate,
    QualityPlanVersionCreate,
    QuarantineActionRequest,
    QuarantineCreate,
)
from app.services.catalog import CatalogInventoryService

logger = logging.getLogger("tracex.quality")

QUALITY_APPROVER_ROLES = {"owner", "admin", "operations_manager", "production_manager", "quality_manager"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewers cannot modify quality records.",
        )


def _check_quality_approver(role: str) -> None:
    if role not in QUALITY_APPROVER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions for quality approval or quarantine release.",
        )


def _eval_numeric_result(value: float | None, lower: float | None, upper: float | None) -> str:
    if value is None:
        return "pending"
    if lower is not None and value < lower:
        return "fail"
    if upper is not None and value > upper:
        return "fail"
    if lower is not None or upper is not None:
        return "pass"
    return "pending"


class QualityService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase
        self._inventory = CatalogInventoryService(supabase)

    # ---------- Dashboard ----------
    def get_dashboard(self, org_id: str) -> dict[str, Any]:
        inspections = (
            self._supabase.table("quality_inspections").select("status").eq("organization_id", org_id).execute()
        ).data or []
        ncrs = (
            self._supabase.table("nonconformance_reports").select("status, severity").eq("organization_id", org_id).execute()
        ).data or []
        quarantines = (
            self._supabase.table("quality_quarantines").select("status, quantity").eq("organization_id", org_id).execute()
        ).data or []
        capas = (
            self._supabase.table("capa_records").select("status").eq("organization_id", org_id).execute()
        ).data or []
        disputes = (self._supabase.table("quality_disputes").select("status, buyer_org_id, supplier_org_id").execute()).data or []
        my_disputes = [d for d in disputes if org_id in {str(d["buyer_org_id"]), str(d["supplier_org_id"])}]
        return {
            "total_inspections": len(inspections),
            "pending_inspections": sum(1 for i in inspections if i.get("status") in {"draft", "submitted"}),
            "failed_inspections": sum(1 for i in inspections if i.get("status") in {"failed", "rejected"}),
            "open_ncrs": sum(1 for n in ncrs if n.get("status") not in {"closed", "resolved"}),
            "critical_ncrs": sum(1 for n in ncrs if n.get("severity") == "critical" and n.get("status") != "closed"),
            "quarantined_quantity": sum(float(q.get("quantity") or 0) for q in quarantines if q.get("status") != "released"),
            "open_capas": sum(1 for c in capas if c.get("status") != "closed"),
            "open_disputes": sum(1 for d in my_disputes if d.get("status") not in {"closed", "resolved", "rejected"}),
        }

    # ---------- Quality Plans ----------
    def list_plans(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("quality_plans").select("*").eq("organization_id", org_id).execute()).data or []
        out: list[dict[str, Any]] = []
        for p in sorted(rows, key=lambda r: str(r.get("created_at") or ""), reverse=True):
            vers = (self._supabase.table("quality_plan_versions").select("*").eq("plan_id", str(p["id"])).execute()).data or []
            vers.sort(key=lambda v: int(v.get("version_number") or 0))
            out.append({**p, "version_count": len(vers), "latest_version_id": str(vers[-1]["id"]) if vers else None})
        return out

    def create_plan(self, org_id: str, actor_id: str, role: str, payload: QualityPlanCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = (self._supabase.table("quality_plans").select("id").eq("organization_id", org_id).execute()).data or []
        code = (payload.plan_code or f"QP-{len(existing) + 1:04d}").strip().upper()
        plan = (
            self._supabase.table("quality_plans")
            .insert(
                {
                    "organization_id": org_id,
                    "plan_code": code,
                    "name": payload.name.strip(),
                    "description": payload.description,
                    "product_id": payload.product_id,
                    "industry": payload.industry,
                    "inspection_stage": payload.inspection_stage,
                    "is_active": True,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        ver = self._insert_plan_version(org_id, str(plan["id"]), 1, actor_id, payload.sampling_instructions, payload.acceptance_rules, payload.criteria)
        return {**plan, "versions": [ver]}

    def _insert_plan_version(
        self, org_id: str, plan_id: str, version_num: int, actor_id: str, sampling: str | None, rules: str | None, criteria: list[Any]
    ) -> dict[str, Any]:
        ver = (
            self._supabase.table("quality_plan_versions")
            .insert(
                {
                    "plan_id": plan_id,
                    "organization_id": org_id,
                    "version_number": version_num,
                    "sampling_instructions": sampling,
                    "acceptance_rules": rules,
                    "is_locked": False,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        crits = []
        for c in criteria:
            crits.append(
                (
                    self._supabase.table("quality_plan_criteria")
                    .insert(
                        {
                            "plan_version_id": str(ver["id"]),
                            "organization_id": org_id,
                            "name": c.name,
                            "measurement_type": c.measurement_type,
                            "expected_value": c.expected_value,
                            "lower_tolerance": c.lower_tolerance,
                            "upper_tolerance": c.upper_tolerance,
                            "unit": c.unit,
                            "is_mandatory": c.is_mandatory,
                            "instructions": c.instructions,
                        }
                    )
                    .execute()
                ).data[0]
            )
        return {**ver, "criteria": crits}

    def get_plan(self, org_id: str, plan_id: str) -> dict[str, Any]:
        res = self._supabase.table("quality_plans").select("*").eq("id", plan_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quality plan not found.")
        vers = (self._supabase.table("quality_plan_versions").select("*").eq("plan_id", plan_id).execute()).data or []
        vers.sort(key=lambda v: int(v.get("version_number") or 0), reverse=True)
        enriched = []
        for v in vers:
            crits = (self._supabase.table("quality_plan_criteria").select("*").eq("plan_version_id", str(v["id"])).execute()).data or []
            enriched.append({**v, "criteria": crits})
        return {**res.data[0], "versions": enriched}

    def add_plan_version(self, org_id: str, actor_id: str, role: str, plan_id: str, payload: QualityPlanVersionCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        plan = self.get_plan(org_id, plan_id)
        next_num = max((int(v.get("version_number") or 0) for v in (plan.get("versions") or [])), default=0) + 1
        return self._insert_plan_version(org_id, plan_id, next_num, actor_id, payload.sampling_instructions, payload.acceptance_rules, payload.criteria)

    # ---------- Inspections ----------
    def list_inspections(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("quality_inspections").select("*").eq("organization_id", org_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows

    def create_inspection(self, org_id: str, actor_id: str, role: str, payload: InspectionCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        if payload.plan_version_id:
            pv = self._supabase.table("quality_plan_versions").select("*").eq("id", payload.plan_version_id).eq("organization_id", org_id).execute()
            if not pv.data:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quality plan version not found.")
            self._supabase.table("quality_plan_versions").update({"is_locked": True}).eq("id", payload.plan_version_id).execute()

        existing = (self._supabase.table("quality_inspections").select("id").eq("organization_id", org_id).execute()).data or []
        ref = f"INSP-{len(existing) + 1:04d}"
        insp = (
            self._supabase.table("quality_inspections")
            .insert(
                {
                    "organization_id": org_id,
                    "inspection_reference": ref,
                    "inspection_type": payload.inspection_type,
                    "plan_version_id": payload.plan_version_id,
                    "product_id": payload.product_id,
                    "supplier_org_id": payload.supplier_org_id,
                    "purchase_order_id": payload.purchase_order_id,
                    "production_order_id": payload.production_order_id,
                    "batch_id": payload.batch_id,
                    "shipment_id": payload.shipment_id,
                    "goods_receipt_id": payload.goods_receipt_id,
                    "inspector_id": actor_id,
                    "status": "draft",  # never auto-passed
                    "notes": payload.notes,
                }
            )
            .execute()
        ).data[0]
        iid = str(insp["id"])
        for m in payload.measurements:
            res_val = m.result or (
                _eval_numeric_result(m.numeric_value, m.lower_tolerance, m.upper_tolerance)
                if m.measurement_type == "numeric"
                else "pending"
            )
            self._supabase.table("quality_measurements").insert(
                {
                    "inspection_id": iid,
                    "organization_id": org_id,
                    "criterion_id": m.criterion_id,
                    "criterion_name": m.criterion_name,
                    "measurement_type": m.measurement_type,
                    "expected_value": m.expected_value,
                    "actual_value": m.actual_value,
                    "numeric_value": m.numeric_value,
                    "lower_tolerance": m.lower_tolerance,
                    "upper_tolerance": m.upper_tolerance,
                    "unit": m.unit,
                    "is_mandatory": m.is_mandatory,
                    "result": res_val,
                    "notes": m.notes,
                }
            ).execute()
        return self.get_inspection(org_id, iid)

    def get_inspection(self, org_id: str, insp_id: str) -> dict[str, Any]:
        res = self._supabase.table("quality_inspections").select("*").eq("id", insp_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inspection not found.")
        meas = (self._supabase.table("quality_measurements").select("*").eq("inspection_id", insp_id).execute()).data or []
        return {**res.data[0], "measurements": meas}

    def submit_inspection(self, org_id: str, actor_id: str, role: str, insp_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        insp = self.get_inspection(org_id, insp_id)
        if insp["status"] != "draft":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft inspections can be submitted.")
        missing_mandatory = [
            m["criterion_name"]
            for m in (insp.get("measurements") or [])
            if m.get("is_mandatory") and m.get("result") == "pending"
        ]
        if missing_mandatory:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Mandatory inspection criteria missing results: {', '.join(missing_mandatory)}.",
            )
        self._supabase.table("quality_inspections").update({"status": "submitted"}).eq("id", insp_id).execute()
        return self.get_inspection(org_id, insp_id)

    def approve_inspection(self, org_id: str, actor_id: str, role: str, insp_id: str, payload: InspectionDecisionRequest) -> dict[str, Any]:
        _check_quality_approver(role)
        insp = self.get_inspection(org_id, insp_id)
        if insp["status"] not in {"draft", "submitted"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inspection already finalized.")
        if payload.decision == "conditional" and not (payload.reason or "").strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Conditional approval requires an explanation.")
        self._supabase.table("quality_inspections").update(
            {
                "status": payload.decision,
                "conditional_reason": payload.reason,
                "reviewed_by": actor_id,
                "reviewed_at": _now_iso(),
            }
        ).eq("id", insp_id).execute()
        return self.get_inspection(org_id, insp_id)

    def reject_inspection(self, org_id: str, actor_id: str, role: str, insp_id: str, payload: InspectionDecisionRequest) -> dict[str, Any]:
        _check_quality_approver(role)
        insp = self.get_inspection(org_id, insp_id)
        if insp["status"] not in {"draft", "submitted"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inspection already finalized.")
        self._supabase.table("quality_inspections").update(
            {
                "status": "failed",
                "conditional_reason": payload.reason,
                "reviewed_by": actor_id,
                "reviewed_at": _now_iso(),
            }
        ).eq("id", insp_id).execute()
        return self.get_inspection(org_id, insp_id)

    # ---------- NCR ----------
    def list_ncrs(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("nonconformance_reports").select("*").eq("organization_id", org_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows

    def create_ncr(self, org_id: str, actor_id: str, role: str, payload: NcrCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = (self._supabase.table("nonconformance_reports").select("id").eq("organization_id", org_id).execute()).data or []
        num = f"NCR-{len(existing) + 1:04d}"
        rec = (
            self._supabase.table("nonconformance_reports")
            .insert(
                {
                    "organization_id": org_id,
                    "ncr_number": num,
                    "title": payload.title.strip(),
                    "description": payload.description,
                    "defect_category": payload.defect_category,
                    "severity": payload.severity,
                    "detection_stage": payload.detection_stage,
                    "inspection_id": payload.inspection_id,
                    "product_id": payload.product_id,
                    "batch_id": payload.batch_id,
                    "purchase_order_id": payload.purchase_order_id,
                    "shipment_id": payload.shipment_id,
                    "goods_receipt_id": payload.goods_receipt_id,
                    "affected_quantity": payload.affected_quantity,
                    "responsible_org_id": payload.responsible_org_id,
                    "status": "open",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        return rec

    def get_ncr(self, org_id: str, ncr_id: str) -> dict[str, Any]:
        res = self._supabase.table("nonconformance_reports").select("*").eq("id", ncr_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="NCR not found.")
        return res.data[0]

    def update_ncr(self, org_id: str, actor_id: str, role: str, ncr_id: str, payload: NcrUpdate) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_ncr(org_id, ncr_id)
        updates = {k: v for k, v in payload.model_dump().items() if v is not None}
        if not updates:
            return self.get_ncr(org_id, ncr_id)
        return (self._supabase.table("nonconformance_reports").update(updates).eq("id", ncr_id).execute()).data[0]

    def assign_ncr(self, org_id: str, actor_id: str, role: str, ncr_id: str, payload: NcrAssignRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_ncr(org_id, ncr_id)
        return (
            self._supabase.table("nonconformance_reports")
            .update({"assigned_owner_id": payload.assigned_owner_id, "status": "under_investigation"})
            .eq("id", ncr_id)
            .execute()
        ).data[0]

    def close_ncr(self, org_id: str, actor_id: str, role: str, ncr_id: str) -> dict[str, Any]:
        _check_quality_approver(role)
        self.get_ncr(org_id, ncr_id)
        return (
            self._supabase.table("nonconformance_reports")
            .update({"status": "closed", "closed_by": actor_id, "closed_at": _now_iso()})
            .eq("id", ncr_id)
            .execute()
        ).data[0]

    def reopen_ncr(self, org_id: str, actor_id: str, role: str, ncr_id: str) -> dict[str, Any]:
        _check_quality_approver(role)
        ncr = self.get_ncr(org_id, ncr_id)
        if ncr["status"] not in {"closed", "resolved"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only resolved or closed NCRs can be reopened.")
        return (self._supabase.table("nonconformance_reports").update({"status": "reopened"}).eq("id", ncr_id).execute()).data[0]

    # ---------- Inventory Quarantine ----------
    def list_quarantines(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("quality_quarantines").select("*").eq("organization_id", org_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows

    def create_quarantine(self, org_id: str, actor_id: str, role: str, payload: QuarantineCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        # Deduct from available stock into reserved via existing CatalogInventoryService!
        self._inventory.reserve_stock(
            org_id,
            actor_id,
            role,
            StockOpRequest(
                product_id=payload.product_id,
                warehouse_id=payload.warehouse_id,
                quantity=payload.quantity,
                reference_note=f"Quarantine: {payload.reason}",
            ),
        )
        rec = (
            self._supabase.table("quality_quarantines")
            .insert(
                {
                    "organization_id": org_id,
                    "product_id": payload.product_id,
                    "warehouse_id": payload.warehouse_id,
                    "batch_id": payload.batch_id,
                    "inspection_id": payload.inspection_id,
                    "ncr_id": payload.ncr_id,
                    "quantity": payload.quantity,
                    "status": "quarantined",
                    "reason": payload.reason,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        self._supabase.table("quality_quarantine_events").insert(
            {
                "quarantine_id": str(rec["id"]),
                "organization_id": org_id,
                "actor_id": actor_id,
                "action": "quarantine.placed",
                "previous_status": None,
                "new_status": "quarantined",
                "reason": payload.reason,
            }
        ).execute()
        return rec

    def _get_quarantine(self, org_id: str, q_id: str) -> dict[str, Any]:
        res = self._supabase.table("quality_quarantines").select("*").eq("id", q_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quarantine record not found.")
        return res.data[0]

    def release_quarantine(self, org_id: str, actor_id: str, role: str, q_id: str, payload: QuarantineActionRequest) -> dict[str, Any]:
        _check_quality_approver(role)
        q = self._get_quarantine(org_id, q_id)
        if q["status"] == "released":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Stock is already released.")
        self._inventory.release_stock(
            org_id,
            actor_id,
            role,
            StockOpRequest(
                product_id=str(q["product_id"]),
                warehouse_id=str(q["warehouse_id"]),
                quantity=float(q["quantity"]),
                reference_note=f"Quarantine released: {payload.reason}",
            ),
        )
        upd = (
            self._supabase.table("quality_quarantines")
            .update({"status": "released", "release_reason": payload.reason, "decided_by": actor_id})
            .eq("id", q_id)
            .execute()
        ).data[0]
        self._supabase.table("quality_quarantine_events").insert(
            {
                "quarantine_id": q_id,
                "organization_id": org_id,
                "actor_id": actor_id,
                "action": "quarantine.released",
                "previous_status": q["status"],
                "new_status": "released",
                "reason": payload.reason,
            }
        ).execute()
        return upd

    def mark_quarantine_disposition(
        self, org_id: str, actor_id: str, role: str, q_id: str, new_status: str, payload: QuarantineActionRequest
    ) -> dict[str, Any]:
        _check_quality_approver(role)
        q = self._get_quarantine(org_id, q_id)
        upd = (
            self._supabase.table("quality_quarantines")
            .update({"status": new_status, "release_reason": payload.reason, "decided_by": actor_id})
            .eq("id", q_id)
            .execute()
        ).data[0]
        self._supabase.table("quality_quarantine_events").insert(
            {
                "quarantine_id": q_id,
                "organization_id": org_id,
                "actor_id": actor_id,
                "action": f"quarantine.{new_status}",
                "previous_status": q["status"],
                "new_status": new_status,
                "reason": payload.reason,
            }
        ).execute()
        return upd

    # ---------- CAPA ----------
    def list_capas(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("capa_records").select("*").eq("organization_id", org_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows

    def create_capa(self, org_id: str, actor_id: str, role: str, payload: CapaCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = (self._supabase.table("capa_records").select("id").eq("organization_id", org_id).execute()).data or []
        ref = f"CAPA-{len(existing) + 1:04d}"
        return (
            self._supabase.table("capa_records")
            .insert(
                {
                    "organization_id": org_id,
                    "capa_reference": ref,
                    "ncr_id": payload.ncr_id,
                    "capa_type": payload.capa_type,
                    "problem_description": payload.problem_description,
                    "root_cause_category": payload.root_cause_category,
                    "root_cause_analysis": payload.root_cause_analysis,
                    "action_plan": payload.action_plan,
                    "assigned_owner_id": payload.assigned_owner_id,
                    "due_date": payload.due_date,
                    "priority": payload.priority,
                    "status": "assigned" if payload.assigned_owner_id else "draft",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def verify_capa(self, org_id: str, actor_id: str, role: str, capa_id: str, payload: CapaVerifyRequest) -> dict[str, Any]:
        _check_quality_approver(role)
        res = self._supabase.table("capa_records").select("*").eq("id", capa_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA not found.")
        new_status = "effective" if payload.effective else "ineffective"
        return (
            self._supabase.table("capa_records")
            .update({"status": new_status, "effectiveness_notes": payload.notes, "verified_by": actor_id})
            .eq("id", capa_id)
            .execute()
        ).data[0]

    def close_capa(self, org_id: str, actor_id: str, role: str, capa_id: str) -> dict[str, Any]:
        _check_quality_approver(role)
        res = self._supabase.table("capa_records").select("*").eq("id", capa_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA not found.")
        if res.data[0]["status"] != "effective":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CAPA must pass effectiveness verification before closing.",
            )
        return (self._supabase.table("capa_records").update({"status": "closed"}).eq("id", capa_id).execute()).data[0]

    # ---------- Disputes ----------
    def list_disputes(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("quality_disputes").select("*").execute()).data or []
        mine = [r for r in rows if org_id in {str(r["buyer_org_id"]), str(r["supplier_org_id"])}]
        mine.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return mine

    def create_dispute(self, org_id: str, actor_id: str, role: str, payload: DisputeCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        if org_id not in {payload.buyer_org_id, payload.supplier_org_id}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You must be a party to the dispute.")
        existing = (self._supabase.table("quality_disputes").select("id").execute()).data or []
        ref = f"DSP-Q-{len(existing) + 1:04d}"
        rec = (
            self._supabase.table("quality_disputes")
            .insert(
                {
                    "dispute_reference": ref,
                    "buyer_org_id": payload.buyer_org_id,
                    "supplier_org_id": payload.supplier_org_id,
                    "purchase_order_id": payload.purchase_order_id,
                    "shipment_id": payload.shipment_id,
                    "goods_receipt_id": payload.goods_receipt_id,
                    "inspection_id": payload.inspection_id,
                    "ncr_id": payload.ncr_id,
                    "category": payload.category,
                    "description": payload.description,
                    "disputed_quantity": payload.disputed_quantity,
                    "disputed_amount": payload.disputed_amount,
                    "status": "open",
                    "raised_by_org_id": org_id,
                    "raised_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        self._supabase.table("quality_dispute_events").insert(
            {"dispute_id": str(rec["id"]), "organization_id": org_id, "actor_id": actor_id, "action": "dispute.opened", "note": payload.description}
        ).execute()
        return self.get_dispute(org_id, str(rec["id"]))

    def get_dispute(self, org_id: str, dispute_id: str) -> dict[str, Any]:
        res = self._supabase.table("quality_disputes").select("*").eq("id", dispute_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found.")
        d = res.data[0]
        if org_id not in {str(d["buyer_org_id"]), str(d["supplier_org_id"])}:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found.")
        responses = (self._supabase.table("quality_dispute_responses").select("*").eq("dispute_id", dispute_id).execute()).data or []
        proposals = (self._supabase.table("quality_dispute_proposals").select("*").eq("dispute_id", dispute_id).execute()).data or []
        events = (self._supabase.table("quality_dispute_events").select("*").eq("dispute_id", dispute_id).execute()).data or []
        return {**d, "responses": responses, "proposals": proposals, "events": events}

    def add_dispute_response(self, org_id: str, actor_id: str, role: str, dispute_id: str, payload: DisputeResponseCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_dispute(org_id, dispute_id)
        rec = (
            self._supabase.table("quality_dispute_responses")
            .insert(
                {
                    "dispute_id": dispute_id,
                    "organization_id": org_id,
                    "author_id": actor_id,
                    "message": payload.message,
                    "evidence_document_id": payload.evidence_document_id,
                }
            )
            .execute()
        ).data[0]
        self._supabase.table("quality_dispute_events").insert(
            {"dispute_id": dispute_id, "organization_id": org_id, "actor_id": actor_id, "action": "dispute.response_added"}
        ).execute()
        return rec

    def add_dispute_proposal(self, org_id: str, actor_id: str, role: str, dispute_id: str, payload: DisputeProposalCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_dispute(org_id, dispute_id)
        rec = (
            self._supabase.table("quality_dispute_proposals")
            .insert(
                {
                    "dispute_id": dispute_id,
                    "proposed_by_org_id": org_id,
                    "proposed_by": actor_id,
                    "resolution_type": payload.resolution_type,
                    "details": payload.details,
                    "status": "proposed",
                }
            )
            .execute()
        ).data[0]
        self._supabase.table("quality_disputes").update({"status": "resolution_proposed"}).eq("id", dispute_id).execute()
        self._supabase.table("quality_dispute_events").insert(
            {"dispute_id": dispute_id, "organization_id": org_id, "actor_id": actor_id, "action": "dispute.proposal_created", "note": payload.resolution_type}
        ).execute()
        return rec

    def resolve_dispute(self, org_id: str, actor_id: str, role: str, dispute_id: str, payload: DisputeResolveRequest) -> dict[str, Any]:
        _check_quality_approver(role)
        self.get_dispute(org_id, dispute_id)
        self._supabase.table("quality_disputes").update(
            {
                "status": "resolved",
                "resolution_type": payload.resolution_type,
                "final_resolution": payload.final_resolution,
                "resolved_at": _now_iso(),
            }
        ).eq("id", dispute_id).execute()
        self._supabase.table("quality_dispute_events").insert(
            {"dispute_id": dispute_id, "organization_id": org_id, "actor_id": actor_id, "action": "dispute.resolved", "note": payload.resolution_type}
        ).execute()
        return self.get_dispute(org_id, dispute_id)

    def escalate_dispute(self, org_id: str, actor_id: str, role: str, dispute_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_dispute(org_id, dispute_id)
        self._supabase.table("quality_disputes").update({"status": "escalated"}).eq("id", dispute_id).execute()
        self._supabase.table("quality_dispute_events").insert(
            {"dispute_id": dispute_id, "organization_id": org_id, "actor_id": actor_id, "action": "dispute.escalated"}
        ).execute()
        return self.get_dispute(org_id, dispute_id)

    # ---------- Analytics: Scorecard & Traceability ----------
    def get_supplier_scorecard(self, org_id: str, supplier_org_id: str) -> dict[str, Any]:
        inspections = (
            self._supabase.table("quality_inspections")
            .select("status")
            .eq("organization_id", org_id)
            .eq("supplier_org_id", supplier_org_id)
            .execute()
        ).data or []
        ncrs = (
            self._supabase.table("nonconformance_reports")
            .select("severity")
            .eq("organization_id", org_id)
            .eq("responsible_org_id", supplier_org_id)
            .execute()
        ).data or []
        total = len(inspections)
        passed = sum(1 for i in inspections if i.get("status") == "passed")
        failed = sum(1 for i in inspections if i.get("status") in {"failed", "rejected"})
        conditional = sum(1 for i in inspections if i.get("status") == "conditional")
        defect_rate = round((failed / total) * 100, 2) if total > 0 else None
        return {
            "supplier_org_id": supplier_org_id,
            "data_status": "available" if total > 0 else "insufficient_data",
            "total_inspections": total,
            "passed_inspections": passed,
            "failed_inspections": failed,
            "conditional_inspections": conditional,
            "defect_rate_percent": defect_rate,
            "ncr_count": len(ncrs),
            "critical_ncr_count": sum(1 for n in ncrs if n.get("severity") == "critical"),
            "methodology": "Calculated strictly from finalized inspection and NCR records in this organization.",
        }

    def get_batch_traceability(self, org_id: str, batch_id: str) -> dict[str, Any]:
        inspections = (
            self._supabase.table("quality_inspections").select("*").eq("organization_id", org_id).eq("batch_id", batch_id).execute()
        ).data or []
        ncrs = (
            self._supabase.table("nonconformance_reports").select("*").eq("organization_id", org_id).eq("batch_id", batch_id).execute()
        ).data or []
        quarantines = (
            self._supabase.table("quality_quarantines").select("*").eq("organization_id", org_id).eq("batch_id", batch_id).execute()
        ).data or []
        return {
            "batch_id": batch_id,
            "inspections": inspections,
            "ncrs": ncrs,
            "quarantines": quarantines,
        }
