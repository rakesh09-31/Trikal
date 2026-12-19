"""Phase J Services: Typed Tool Registry, BI Analytics, Deterministic Risk Engine, Predictions & AI Assistant."""

from datetime import date, datetime, timezone
import logging
import re
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.ai_intelligence import (
    AiAskRequest,
    AiConversationCreate,
    AiReportCreateRequest,
    RiskActionRequest,
)
from app.services.catalog import CatalogInventoryService
from app.services.collaboration import CollaborationService
from app.services.finance import FinanceService
from app.services.logistics import LogisticsService
from app.services.production import ProductionService
from app.services.quality import QualityService

logger = logging.getLogger("tracex.ai_intelligence")

SQL_INJECTION_PATTERNS = re.compile(
    r"\b(drop\s+table|delete\s+from|truncate\s+table|select\s+\*\s+from|insert\s+into|alter\s+table|;\s*--)\b",
    re.IGNORECASE,
)

MIN_PREDICTION_SAMPLE = 5

ALLOWED_TOOLS: dict[str, dict[str, Any]] = {
    "get_receivables_summary": {"module": "finance", "min_role": "viewer"},
    "get_payables_summary": {"module": "finance", "min_role": "viewer"},
    "get_inventory_summary": {"module": "inventory", "min_role": "viewer"},
    "get_production_summary": {"module": "production", "min_role": "viewer"},
    "get_shipment_summary": {"module": "logistics", "min_role": "viewer"},
    "get_quality_summary": {"module": "quality", "min_role": "viewer"},
    "get_pending_approvals": {"module": "collaboration", "min_role": "viewer"},
    "get_overdue_tasks": {"module": "collaboration", "min_role": "viewer"},
}


def _today_iso() -> str:
    return date.today().isoformat()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AiIntelligenceService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase
        self._finance = FinanceService(supabase)
        self._inventory = CatalogInventoryService(supabase)
        self._production = ProductionService(supabase)
        self._logistics = LogisticsService(supabase)
        self._quality = QualityService(supabase)
        self._collab = CollaborationService(supabase)

    def _audit_tool(self, org_id: str, user_id: str, tool_name: str, status_val: str, count: int | None = None) -> None:
        self._supabase.table("ai_query_audit_events").insert(
            {
                "organization_id": org_id,
                "user_id": user_id,
                "tool_name": tool_name,
                "status": status_val,
                "result_count": count,
            }
        ).execute()

    # ---------- Tool Registry Execution ----------
    def list_tools(self) -> list[dict[str, Any]]:
        return [{"name": k, **v} for k, v in ALLOWED_TOOLS.items()]

    def execute_tool(self, org_id: str, user_id: str, role: str, tool_name: str, currency: str = "INR") -> dict[str, Any]:
        if tool_name not in ALLOWED_TOOLS:
            self._audit_tool(org_id, user_id, tool_name, "denied", 0)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Tool '{tool_name}' is not in the authorized registry.")

        if tool_name == "get_receivables_summary":
            data = self._finance.get_receivables_summary(org_id, currency)
        elif tool_name == "get_payables_summary":
            data = self._finance.get_payables_summary(org_id, currency)
        elif tool_name == "get_inventory_summary":
            data = self._inventory.get_inventory_summary(org_id).model_dump()
        elif tool_name == "get_production_summary":
            data = self._production.get_dashboard_summary(org_id)
        elif tool_name == "get_shipment_summary":
            ships = self._logistics.list_shipments(org_id)
            today = _today_iso()
            data = {
                "total_shipments": len(ships),
                "in_transit": sum(1 for s in ships if s.get("status") == "in_transit"),
                "delayed": sum(
                    1
                    for s in ships
                    if s.get("estimated_delivery_date")
                    and str(s["estimated_delivery_date"]) < today
                    and s.get("status") not in {"delivered", "cancelled"}
                ),
            }
        elif tool_name == "get_quality_summary":
            data = self._quality.get_dashboard(org_id)
        elif tool_name == "get_pending_approvals":
            rows = [a for a in self._collab.list_approvals(org_id) if a.get("status") == "pending"]
            data = {"pending_count": len(rows), "items": rows[:20]}
        elif tool_name == "get_overdue_tasks":
            rows = [t for t in self._collab.list_tasks(org_id) if t.get("is_overdue")]
            data = {"overdue_count": len(rows), "items": rows[:20]}
        else:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool handler missing.")

        self._audit_tool(org_id, user_id, tool_name, "allowed", 1)
        return data

    # ---------- Business Intelligence Dashboard ----------
    def get_analytics_overview(self, org_id: str, currency: str = "INR") -> dict[str, Any]:
        ar = self._finance.get_receivables_summary(org_id, currency)
        ap = self._finance.get_payables_summary(org_id, currency)
        inv = self._inventory.get_inventory_summary(org_id).model_dump()
        prod = self._production.get_dashboard_summary(org_id)
        qual = self._quality.get_dashboard(org_id)
        ships = self._logistics.list_shipments(org_id)
        tasks = self._collab.list_tasks(org_id)
        approvals = self._collab.list_approvals(org_id)
        today = _today_iso()

        return {
            "currency": currency.upper(),
            "generated_at": _now_iso(),
            "financial": {
                "total_receivables": ar["total_outstanding"],
                "total_payables": ap["total_outstanding"],
                "overdue_receivables": ar["total_overdue"],
                "verified_received": ar["total_verified_paid"],
                "disputed_amount": ar["total_disputed"] + ap["total_disputed"],
                "aging_ar": ar["aging"],
            },
            "inventory": inv,
            "production": prod,
            "logistics": {
                "total_shipments": len(ships),
                "in_transit": sum(1 for s in ships if s.get("status") == "in_transit"),
                "delivered": sum(1 for s in ships if s.get("status") == "delivered"),
                "delayed": sum(
                    1
                    for s in ships
                    if s.get("estimated_delivery_date")
                    and str(s["estimated_delivery_date"]) < today
                    and s.get("status") not in {"delivered", "cancelled"}
                ),
            },
            "quality": qual,
            "collaboration": {
                "pending_approvals": sum(1 for a in approvals if a.get("status") == "pending"),
                "overdue_tasks": sum(1 for t in tasks if t.get("is_overdue")),
                "total_tasks": len(tasks),
            },
            "data_note": "All figures are computed strictly from authorized records in this organization. Incompatible currencies are never mixed.",
        }

    # ---------- Deterministic Risk Detection Engine ----------
    def detect_risks(self, org_id: str, currency: str = "INR") -> list[dict[str, Any]]:
        today = _today_iso()
        findings: list[dict[str, Any]] = []

        # 1. Overdue invoices
        ar = self._finance.get_receivables_summary(org_id, currency)
        for inv in ar["invoices"]:
            if inv.get("payment_status") == "overdue":
                findings.append(
                    {
                        "risk_category": "overdue_invoice",
                        "severity": "high",
                        "entity_type": "invoice",
                        "entity_id": inv["id"],
                        "title": f"Overdue invoice {inv['invoice_number']}",
                        "description": f"Outstanding {inv['currency']} {inv['outstanding_amount']} past due date {inv['due_date']}.",
                        "detection_rule": "due_date < today AND verified_paid < total_amount",
                        "supporting_data": {"invoice_number": inv["invoice_number"], "outstanding": inv["outstanding_amount"], "currency": inv["currency"]},
                        "suggested_action": "Review payment status and send a follow-up reminder.",
                    }
                )

        # 2. Delayed shipments
        for s in self._logistics.list_shipments(org_id):
            if s.get("estimated_delivery_date") and str(s["estimated_delivery_date"]) < today and s.get("status") not in {"delivered", "cancelled"}:
                findings.append(
                    {
                        "risk_category": "delayed_shipment",
                        "severity": "high",
                        "entity_type": "shipment",
                        "entity_id": s["id"],
                        "title": f"Delayed shipment {s['shipment_reference']}",
                        "description": f"Expected delivery {s['estimated_delivery_date']} passed; current status '{s['status']}'.",
                        "detection_rule": "estimated_delivery_date < today AND status NOT IN ('delivered', 'cancelled')",
                        "supporting_data": {"shipment_reference": s["shipment_reference"], "status": s["status"]},
                        "suggested_action": "Contact assigned logistics provider or review latest tracking event.",
                    }
                )

        # 3. Low stock inventory
        for b in self._inventory.list_inventory(org_id):
            if b.reorder_threshold > 0 and b.available_qty <= b.reorder_threshold:
                findings.append(
                    {
                        "risk_category": "inventory_shortage",
                        "severity": "medium",
                        "entity_type": "product",
                        "entity_id": b.product_id,
                        "title": f"Low stock: {b.product_name}",
                        "description": f"Available {b.available_qty} is at or below reorder threshold {b.reorder_threshold}.",
                        "detection_rule": "available_qty <= reorder_threshold",
                        "supporting_data": {"sku": b.product_sku, "available_qty": b.available_qty, "threshold": b.reorder_threshold},
                        "suggested_action": "Consider creating an internal procurement request (requires human approval).",
                    }
                )

        # 4. Failed quality inspections & open critical NCRs
        qual = self._quality.get_dashboard(org_id)
        if qual["failed_inspections"] > 0:
            findings.append(
                {
                    "risk_category": "quality_failure",
                    "severity": "critical" if qual["critical_ncrs"] > 0 else "high",
                    "entity_type": "quality",
                    "entity_id": None,
                    "title": f"{qual['failed_inspections']} failed quality inspection(s)",
                    "description": f"{qual['open_ncrs']} open NCR(s), {qual['critical_ncrs']} critical.",
                    "detection_rule": "failed_inspections > 0",
                    "supporting_data": qual,
                    "suggested_action": "Investigate open NCRs and confirm affected inventory is quarantined.",
                }
            )

        # 5. Delayed production orders
        prod = self._production.get_dashboard_summary(org_id)
        if prod["delayed_orders"] > 0:
            findings.append(
                {
                    "risk_category": "delayed_production",
                    "severity": "high",
                    "entity_type": "production",
                    "entity_id": None,
                    "title": f"{prod['delayed_orders']} delayed production order(s)",
                    "description": f"{prod['material_shortages']} MRP material shortage(s) detected.",
                    "detection_rule": "expected_completion_date < today AND status NOT IN ('completed', 'cancelled')",
                    "supporting_data": prod,
                    "suggested_action": "Review production schedule and resolve pending material shortages.",
                }
            )

        # 6. Pending approvals & overdue tasks
        pending_appr = [a for a in self._collab.list_approvals(org_id) if a.get("status") == "pending"]
        if pending_appr:
            findings.append(
                {
                    "risk_category": "pending_approval",
                    "severity": "medium",
                    "entity_type": "approval",
                    "entity_id": pending_appr[0]["id"],
                    "title": f"{len(pending_appr)} pending approval(s)",
                    "description": "Transactions are awaiting authorized human sign-off.",
                    "detection_rule": "approval.status == 'pending'",
                    "supporting_data": {"count": len(pending_appr)},
                    "suggested_action": "Open the Approval Inbox to review pending decisions.",
                }
            )

        overdue_tasks = [t for t in self._collab.list_tasks(org_id) if t.get("is_overdue")]
        if overdue_tasks:
            findings.append(
                {
                    "risk_category": "overdue_task",
                    "severity": "medium",
                    "entity_type": "task",
                    "entity_id": overdue_tasks[0]["id"],
                    "title": f"{len(overdue_tasks)} overdue task(s)",
                    "description": "Assigned tasks have passed their due dates.",
                    "detection_rule": "task.due_date < today AND status NOT IN ('completed', 'cancelled')",
                    "supporting_data": {"count": len(overdue_tasks)},
                    "suggested_action": "Reassign or prioritize overdue operational tasks.",
                }
            )

        # Persist snapshots to ai_risk_findings (without duplicating already-open identical titles)
        existing = (
            self._supabase.table("ai_risk_findings")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        existing_titles = {str(r.get("title")) for r in existing if r.get("status") in {"open", "acknowledged", "dismissed"}}
        for f in findings:
            if f["title"] not in existing_titles:
                self._supabase.table("ai_risk_findings").insert(
                    {
                        "organization_id": org_id,
                        **f,
                        "status": "open",
                        "detected_at": _now_iso(),
                    }
                ).execute()
        rows = (
            self._supabase.table("ai_risk_findings")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        ).data or []
        sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        rows.sort(key=lambda r: (sev_rank.get(str(r.get("severity")), 9), str(r.get("detected_at") or "")))
        return rows

    def act_on_risk(self, org_id: str, actor_id: str, role: str, risk_id: str, payload: RiskActionRequest) -> dict[str, Any]:
        if role == "viewer":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot update risk findings.")
        res = (
            self._supabase.table("ai_risk_findings")
            .select("*")
            .eq("id", risk_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Risk finding not found.")
        status_map = {"acknowledge": "acknowledged", "dismiss": "dismissed", "resolve": "resolved"}
        upd = (
            self._supabase.table("ai_risk_findings")
            .update({"status": status_map[payload.action], "dismiss_reason": payload.reason})
            .eq("id", risk_id)
            .execute()
        ).data[0]
        self._supabase.table("ai_risk_actions").insert(
            {"risk_id": risk_id, "organization_id": org_id, "actor_id": actor_id, "action": payload.action, "reason": payload.reason}
        ).execute()
        return upd

    # ---------- Honest Predictive Insights ----------
    def get_predictions(self, org_id: str, currency: str = "INR") -> list[dict[str, Any]]:
        invoices = self._finance.get_receivables_summary(org_id, currency)["invoices"]
        ships = self._logistics.list_shipments(org_id)
        delivered = [s for s in ships if s.get("status") == "delivered"]

        results: list[dict[str, Any]] = []
        if len(invoices) < MIN_PREDICTION_SAMPLE:
            results.append(
                {
                    "metric": "receivable_collection_timing",
                    "status": "insufficient_data",
                    "sample_size": len(invoices),
                    "min_required": MIN_PREDICTION_SAMPLE,
                    "method": "historical_average_days_to_pay",
                    "message": f"Prediction unavailable: need at least {MIN_PREDICTION_SAMPLE} invoices, found {len(invoices)}.",
                }
            )
        else:
            overdue_ratio = round(sum(1 for i in invoices if i.get("payment_status") == "overdue") / len(invoices), 2)
            results.append(
                {
                    "metric": "receivable_collection_timing",
                    "status": "available",
                    "sample_size": len(invoices),
                    "method": "statistical_overdue_ratio",
                    "value": overdue_ratio,
                    "limitations": "Simple historical ratio; not a trained ML model.",
                }
            )

        if len(delivered) < MIN_PREDICTION_SAMPLE:
            results.append(
                {
                    "metric": "late_shipment_probability",
                    "status": "insufficient_data",
                    "sample_size": len(delivered),
                    "min_required": MIN_PREDICTION_SAMPLE,
                    "method": "historical_late_delivery_ratio",
                    "message": f"Prediction unavailable: need at least {MIN_PREDICTION_SAMPLE} delivered shipments, found {len(delivered)}.",
                }
            )
        else:
            late = sum(
                1
                for s in delivered
                if s.get("actual_delivery_date") and s.get("estimated_delivery_date") and str(s["actual_delivery_date"]) > str(s["estimated_delivery_date"])
            )
            results.append(
                {
                    "metric": "late_shipment_probability",
                    "status": "available",
                    "sample_size": len(delivered),
                    "method": "statistical_late_ratio",
                    "value": round(late / len(delivered), 2),
                    "limitations": "Historical heuristic based on recorded dates; excludes external traffic/weather factors.",
                }
            )
        return results

    # ---------- Conversational AI Business Assistant ----------
    def list_conversations(self, org_id: str, user_id: str) -> list[dict[str, Any]]:
        rows = (
            self._supabase.table("ai_business_conversations")
            .select("*")
            .eq("organization_id", org_id)
            .eq("user_id", user_id)
            .execute()
        ).data or []
        rows.sort(key=lambda r: str(r.get("updated_at") or ""), reverse=True)
        return rows

    def create_conversation(self, org_id: str, user_id: str, payload: AiConversationCreate) -> dict[str, Any]:
        return (
            self._supabase.table("ai_business_conversations")
            .insert({"organization_id": org_id, "user_id": user_id, "title": payload.title.strip(), "status": "active"})
            .execute()
        ).data[0]

    def list_messages(self, org_id: str, user_id: str, conv_id: str) -> list[dict[str, Any]]:
        c_res = (
            self._supabase.table("ai_business_conversations")
            .select("id")
            .eq("id", conv_id)
            .eq("organization_id", org_id)
            .eq("user_id", user_id)
            .execute()
        )
        if not c_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI conversation not found.")
        rows = (self._supabase.table("ai_business_messages").select("*").eq("conversation_id", conv_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""))
        return rows

    def ask(self, org_id: str, user_id: str, role: str, conv_id: str, payload: AiAskRequest) -> dict[str, Any]:
        # Verify ownership
        self.list_messages(org_id, user_id, conv_id)

        # Reject arbitrary SQL / prompt-injection SQL attempts explicitly
        if SQL_INJECTION_PATTERNS.search(payload.question):
            self._audit_tool(org_id, user_id, "raw_sql_rejected", "denied", 0)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Arbitrary SQL execution is not permitted. Ask a natural-language business question.",
            )

        self._supabase.table("ai_business_messages").insert(
            {"conversation_id": conv_id, "organization_id": org_id, "role": "user", "content": payload.question.strip(), "sources": [], "metadata": {}}
        ).execute()

        # Deterministic, authorized tool routing
        q = payload.question.lower()
        sources: list[str] = []
        lines: list[str] = []
        currency = payload.currency.upper()

        if any(w in q for w in ("health", "summary", "issue", "attention", "overview", "risk")):
            risks = self.detect_risks(org_id, currency)
            ov = self.get_analytics_overview(org_id, currency)
            sources = ["finance", "inventory", "production", "logistics", "quality", "collaboration"]
            lines.append(f"Business Health Summary ({currency}, as of {_now_iso()}):")
            lines.append(
                f"- Receivables: {currency} {ov['financial']['total_receivables']} (Overdue: {ov['financial']['overdue_receivables']})"
            )
            lines.append(f"- Payables: {currency} {ov['financial']['total_payables']}")
            lines.append(f"- Active Production: {ov['production']['active_orders']} (Delayed: {ov['production']['delayed_orders']})")
            lines.append(f"- Open Risks Detected: {len(risks)}")
            for idx, r in enumerate(risks[:5], start=1):
                lines.append(f"  {idx}. [{str(r['severity']).upper()}] {r['title']} — {r['description']}")
            lines.append("Note: No sensitive actions (payments, approvals, quarantine releases) are ever executed automatically.")
        elif any(w in q for w in ("receivable", "overdue", "invoice", "owed")):
            data = self.execute_tool(org_id, user_id, role, "get_receivables_summary", currency)
            sources = ["finance"]
            lines.append(
                f"Receivables ({currency}, source: finance): Outstanding {currency} {data['total_outstanding']}, "
                f"Overdue {currency} {data['total_overdue']}, Verified Paid {currency} {data['total_verified_paid']} "
                f"across {data['invoice_count']} invoice(s)."
            )
        elif any(w in q for w in ("payable", "owe")):
            data = self.execute_tool(org_id, user_id, role, "get_payables_summary", currency)
            sources = ["finance"]
            lines.append(f"Payables ({currency}, source: finance): Outstanding {currency} {data['total_outstanding']}, Overdue {currency} {data['total_overdue']}.")
        elif any(w in q for w in ("stock", "inventory", "low")):
            data = self.execute_tool(org_id, user_id, role, "get_inventory_summary", currency)
            sources = ["inventory"]
            lines.append(f"Inventory (source: inventory): {data['total_skus']} SKU(s), {data['low_stock_items']} low-stock item(s), Available {data['total_available_qty']}.")
        elif any(w in q for w in ("approval", "waiting")):
            data = self.execute_tool(org_id, user_id, role, "get_pending_approvals", currency)
            sources = ["collaboration"]
            lines.append(f"Approvals (source: collaboration): {data['pending_count']} request(s) awaiting sign-off.")
        else:
            ov = self.get_analytics_overview(org_id, currency)
            sources = ["analytics"]
            lines.append(
                f"Organization Snapshot ({currency}): AR {ov['financial']['total_receivables']}, "
                f"Delayed Shipments {ov['logistics']['delayed']}, Open NCRs {ov['quality']['open_ncrs']}, "
                f"Pending Approvals {ov['collaboration']['pending_approvals']}."
            )

        reply = self._supabase.table("ai_business_messages").insert(
            {
                "conversation_id": conv_id,
                "organization_id": org_id,
                "role": "assistant",
                "content": "\n".join(lines),
                "sources": sources,
                "metadata": {"currency": currency, "mode": "deterministic_tool_backed", "external_llm_used": False},
            }
        ).execute().data[0]
        return reply

    # ---------- Reports ----------
    def create_report(self, org_id: str, user_id: str, payload: AiReportCreateRequest) -> dict[str, Any]:
        ov = self.get_analytics_overview(org_id, payload.currency)
        return (
            self._supabase.table("ai_report_jobs")
            .insert(
                {
                    "organization_id": org_id,
                    "report_type": payload.report_type,
                    "period_label": payload.period_label,
                    "currency": payload.currency.upper(),
                    "status": "completed",
                    "payload": ov,
                    "created_by": user_id,
                }
            )
            .execute()
        ).data[0]

    def list_reports(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("ai_report_jobs").select("*").eq("organization_id", org_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows
