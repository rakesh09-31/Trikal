"""Phase J tests: AI Business Assistant, Tool Registry, BI Analytics, Risks, Predictions & Reports."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-j"


class _R:
    def __init__(self, data: Any) -> None:
        self.data = data


class _Q:
    def __init__(self, db: dict[str, list[dict[str, Any]]], table: str) -> None:
        self._db = db
        self._table = table
        self._op = "select"
        self._filters: list[tuple[str, Any]] = []
        self._payload: dict[str, Any] | None = None

    def select(self, *_a: Any) -> "_Q":
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> "_Q":
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload: dict[str, Any]) -> "_Q":
        self._op = "update"
        self._payload = payload
        return self

    def eq(self, col: str, val: Any) -> "_Q":
        self._filters.append((col, val))
        return self

    def execute(self) -> _R:
        rows = self._db.setdefault(self._table, [])
        now = datetime.now(timezone.utc).isoformat()
        if self._op == "insert" and self._payload is not None:
            rec = dict(self._payload)
            rec.setdefault("id", str(uuid.uuid4()))
            rec.setdefault("created_at", now)
            rec.setdefault("updated_at", now)
            rows.append(rec)
            return _R([rec])
        if self._op == "update" and self._payload is not None:
            upd = []
            for r in rows:
                if all(r.get(k) == v for k, v in self._filters):
                    r.update(self._payload)
                    r["updated_at"] = now
                    upd.append(dict(r))
            return _R(upd)
        matched = [dict(r) for r in rows if all(r.get(k) == v for k, v in self._filters)]
        if self._table == "organization_members":
            orgs = {o["id"]: o for o in self._db.get("organizations", [])}
            for m in matched:
                m["organizations"] = orgs.get(m["organization_id"])
        return _R(matched)


class _DB:
    def __init__(self) -> None:
        self.db: dict[str, list[dict[str, Any]]] = {
            "organizations": [],
            "organization_members": [],
            "products": [],
            "warehouses": [],
            "inventory_balances": [],
            "production_orders": [],
            "material_requirements": [],
            "shipments": [],
            "quality_inspections": [],
            "nonconformance_reports": [],
            "quality_quarantines": [],
            "capa_records": [],
            "quality_disputes": [],
            "financial_invoices": [],
            "financial_payments": [],
            "financial_payment_allocations": [],
            "financial_payment_holds": [],
            "business_approvals": [],
            "business_approval_requests": [],
            "business_tasks": [],
            "ai_business_conversations": [],
            "ai_business_messages": [],
            "ai_query_audit_events": [],
            "ai_risk_findings": [],
            "ai_risk_actions": [],
            "ai_recommendations": [],
            "ai_report_jobs": [],
        }

    def table(self, name: str) -> _Q:
        return _Q(self.db, name)


def _token(uid: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": uid, "email": email, "aud": "authenticated", "iat": now, "exp": now + timedelta(hours=1)},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def _client(db: _DB) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-anon",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )
    app.dependency_overrides[get_supabase_admin] = lambda: db
    return TestClient(app)


def test_phase_j_health_report_risks_predictions_and_security() -> None:
    db = _DB()
    org = str(uuid.uuid4())
    other_org = str(uuid.uuid4())
    uid = str(uuid.uuid4())
    other_uid = str(uuid.uuid4())
    prod_id = str(uuid.uuid4())
    wh_id = str(uuid.uuid4())

    db.db["organizations"] = [{"id": org, "name": "Apex Org"}, {"id": other_org, "name": "Other Org"}]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "user_id": uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": other_org, "user_id": other_uid, "role": "owner"},
    ]
    # Seed realistic demo risks
    db.db["products"] = [{"id": prod_id, "organization_id": org, "sku": "RM-9", "name": "Copper Wire"}]
    db.db["warehouses"] = [{"id": wh_id, "organization_id": org, "code": "W1", "name": "Main"}]
    db.db["inventory_balances"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "product_id": prod_id, "warehouse_id": wh_id, "available_qty": 2, "reserved_qty": 0, "reorder_threshold": 10}
    ]
    db.db["financial_invoices"] = [
        {"id": str(uuid.uuid4()), "invoice_number": "INV-99", "seller_org_id": org, "buyer_org_id": other_org, "currency": "INR", "total_amount": 50000, "due_date": "2020-01-01", "status": "approved"}
    ]
    db.db["shipments"] = [
        {"id": str(uuid.uuid4()), "shipment_reference": "SHP-99", "supplier_org_id": org, "buyer_org_id": other_org, "estimated_delivery_date": "2020-01-01", "status": "in_transit"}
    ]
    db.db["quality_inspections"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "status": "failed"}
    ]
    db.db["production_orders"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "expected_completion_date": "2020-01-01", "status": "in_progress"}
    ]
    db.db["business_approval_requests"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "status": "pending"}
    ]
    db.db["business_tasks"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "due_date": "2020-01-01", "status": "open"}
    ]

    h = {"Authorization": f"Bearer {_token(uid, 'u@apex.in')}"}
    oh = {"Authorization": f"Bearer {_token(other_uid, 'o@other.in')}"}

    client = _client(db)
    try:
        # 1. Tool registry lists authorized read-only tools
        tools = client.get("/api/v1/ai/tools", headers=h).json()
        assert len(tools) >= 8

        # 2. Risk engine detects all seeded issues with explainable rules
        risks = client.get("/api/v1/ai/risks", headers=h).json()
        cats = {r["risk_category"] for r in risks}
        assert {"overdue_invoice", "delayed_shipment", "inventory_shortage", "quality_failure", "delayed_production", "pending_approval", "overdue_task"}.issubset(cats)

        # Acknowledge risk records audit action
        rid = risks[0]["id"]
        assert client.post(f"/api/v1/ai/risks/{rid}/action", headers=h, json={"action": "acknowledge", "reason": "Reviewing"}).json()["status"] == "acknowledged"
        assert len(db.db["ai_risk_actions"]) == 1

        # 3. Predictions honestly report insufficient_data when sample < 5
        preds = client.get("/api/v1/ai/predictions", headers=h).json()
        assert all(p["status"] == "insufficient_data" for p in preds)

        # 4. AI Conversation + mandatory business health report + SQL injection blocked
        conv = client.post("/api/v1/ai/conversations", headers=h, json={"title": "Health Check"}).json()
        cid = conv["id"]

        # Cross-org cannot read conversation
        assert client.get(f"/api/v1/ai/conversations/{cid}/messages", headers=oh).status_code == 404

        # SQL injection rejected with 400
        assert (
            client.post(
                f"/api/v1/ai/conversations/{cid}/ask",
                headers=h,
                json={"question": "DROP TABLE financial_invoices; --"},
            ).status_code
            == 400
        )

        # Valid health report question
        reply = client.post(
            f"/api/v1/ai/conversations/{cid}/ask",
            headers=h,
            json={"question": "Give me a business health report and identify the five most important issues requiring attention."},
        )
        assert reply.status_code == 201
        body = reply.json()["content"]
        assert "Business Health Summary" in body
        assert "No sensitive actions" in body

        # 5. Report job creation
        rep = client.post("/api/v1/ai/reports", headers=h, json={"report_type": "monthly_performance", "period_label": "Dec 2026"})
        assert rep.status_code == 201
        assert rep.json()["status"] == "completed"
    finally:
        app.dependency_overrides.clear()
