"""Phase G tests: Quality Plans, Inspections, NCRs, Quarantine, CAPA, Disputes, Traceability & Scorecards."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-g"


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
            "inventory_movements": [],
            "quality_plans": [],
            "quality_plan_versions": [],
            "quality_plan_criteria": [],
            "quality_inspections": [],
            "quality_measurements": [],
            "nonconformance_reports": [],
            "quality_quarantines": [],
            "quality_quarantine_events": [],
            "capa_records": [],
            "quality_disputes": [],
            "quality_dispute_responses": [],
            "quality_dispute_proposals": [],
            "quality_dispute_events": [],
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


def test_phase_g_quality_quarantine_capa_disputes_and_scorecard() -> None:
    db = _DB()
    buyer_org = str(uuid.uuid4())
    sup_org = str(uuid.uuid4())
    other_org = str(uuid.uuid4())
    buyer_uid, viewer_uid, sup_uid, other_uid = [str(uuid.uuid4()) for _ in range(4)]
    prod_id = str(uuid.uuid4())
    wh_id = str(uuid.uuid4())
    batch_id = str(uuid.uuid4())

    db.db["organizations"] = [
        {"id": buyer_org, "name": "Buyer Org"},
        {"id": sup_org, "name": "Supplier Org"},
        {"id": other_org, "name": "Other Org"},
    ]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": buyer_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": viewer_uid, "role": "viewer"},
        {"id": str(uuid.uuid4()), "organization_id": sup_org, "user_id": sup_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": other_org, "user_id": other_uid, "role": "owner"},
    ]
    db.db["products"] = [{"id": prod_id, "organization_id": buyer_org, "sku": "P1", "name": "Shaft", "available_quantity": 100}]
    db.db["warehouses"] = [{"id": wh_id, "organization_id": buyer_org, "code": "W1", "name": "WH1"}]
    db.db["inventory_balances"] = [
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "product_id": prod_id, "warehouse_id": wh_id, "available_qty": 100, "reserved_qty": 0}
    ]

    bh = {"Authorization": f"Bearer {_token(buyer_uid, 'b@x.in')}"}
    vh = {"Authorization": f"Bearer {_token(viewer_uid, 'v@x.in')}"}
    sh = {"Authorization": f"Bearer {_token(sup_uid, 's@x.in')}"}
    oh = {"Authorization": f"Bearer {_token(other_uid, 'o@x.in')}"}

    client = _client(db)
    try:
        # 1. Quality Plan v1 + add v2 preserves history
        plan = client.post(
            "/api/v1/quality/plans",
            headers=bh,
            json={
                "name": "Shaft Inspection Plan",
                "inspection_stage": "incoming_material",
                "criteria": [{"name": "Diameter", "measurement_type": "numeric", "lower_tolerance": 11.9, "upper_tolerance": 12.1, "unit": "mm", "is_mandatory": True}],
            },
        ).json()
        pv1 = plan["versions"][0]["id"]
        assert client.post(f"/api/v1/quality/plans/{plan['id']}/versions", headers=bh, json={"criteria": []}).json()["version_number"] == 2

        # 2. Insufficient scorecard before any inspections
        sc0 = client.get(f"/api/v1/quality/suppliers/{sup_org}/scorecard", headers=bh).json()
        assert sc0["data_status"] == "insufficient_data"

        # 3. Inspection with out-of-tolerance numeric value -> auto-evaluated 'fail', plan locked, never auto-passed
        insp = client.post(
            "/api/v1/quality/inspections",
            headers=bh,
            json={
                "inspection_type": "incoming_material",
                "plan_version_id": pv1,
                "product_id": prod_id,
                "supplier_org_id": sup_org,
                "batch_id": batch_id,
                "measurements": [{"criterion_name": "Diameter", "measurement_type": "numeric", "numeric_value": 12.5, "lower_tolerance": 11.9, "upper_tolerance": 12.1, "unit": "mm", "is_mandatory": True}],
            },
        ).json()
        assert insp["status"] == "draft"
        assert insp["measurements"][0]["result"] == "fail"
        assert db.db["quality_plan_versions"][0]["is_locked"] is True

        # Viewer cannot approve inspection
        assert client.post(f"/api/v1/quality/inspections/{insp['id']}/approve", headers=vh, json={"decision": "passed"}).status_code == 403
        # Conditional approval requires reason
        assert client.post(f"/api/v1/quality/inspections/{insp['id']}/approve", headers=bh, json={"decision": "conditional"}).status_code == 400
        # Reject inspection marks failed
        assert client.post(f"/api/v1/quality/inspections/{insp['id']}/reject", headers=bh, json={"decision": "failed", "reason": "Out of tolerance"}).json()["status"] == "failed"

        # 4. NCR creation & close
        ncr = client.post(
            "/api/v1/quality/ncrs",
            headers=bh,
            json={"title": "Oversized shaft", "severity": "critical", "inspection_id": insp["id"], "batch_id": batch_id, "affected_quantity": 20, "responsible_org_id": sup_org},
        ).json()
        ncr_id = ncr["id"]

        # 5. Quarantine deducts from available inventory via CatalogInventoryService
        q = client.post(
            "/api/v1/quality/quarantines",
            headers=bh,
            json={"product_id": prod_id, "warehouse_id": wh_id, "batch_id": batch_id, "ncr_id": ncr_id, "quantity": 20, "reason": "Failed diameter"},
        )
        assert q.status_code == 201
        qid = q.json()["id"]
        assert db.db["inventory_balances"][0]["available_qty"] == 80.0
        assert db.db["inventory_balances"][0]["reserved_qty"] == 20.0
        # Viewer cannot release quarantine
        assert client.post(f"/api/v1/quality/quarantines/{qid}/release", headers=vh, json={"reason": "Please release"}).status_code == 403
        # Authorized release restores stock
        assert client.post(f"/api/v1/quality/quarantines/{qid}/release", headers=bh, json={"reason": "Reworked and verified"}).json()["status"] == "released"
        assert db.db["inventory_balances"][0]["available_qty"] == 100.0

        # 6. CAPA ineffective check prevents closing
        capa = client.post(
            "/api/v1/quality/capas",
            headers=bh,
            json={"ncr_id": ncr_id, "problem_description": "Lathe calibration drift"},
        ).json()
        cid = capa["id"]
        assert client.post(f"/api/v1/quality/capas/{cid}/verify", headers=bh, json={"effective": False, "notes": "Defect recurred"}).json()["status"] == "ineffective"
        assert client.post(f"/api/v1/quality/capas/{cid}/close", headers=bh).status_code == 400
        assert client.post(f"/api/v1/quality/capas/{cid}/verify", headers=bh, json={"effective": True, "notes": "Recalibrated"}).json()["status"] == "effective"
        assert client.post(f"/api/v1/quality/capas/{cid}/close", headers=bh).json()["status"] == "closed"

        # 7. Dispute buyer/supplier responses, proposal, resolution & cross-org isolation
        disp = client.post(
            "/api/v1/quality/disputes",
            headers=bh,
            json={"buyer_org_id": buyer_org, "supplier_org_id": sup_org, "inspection_id": insp["id"], "ncr_id": ncr_id, "category": "product_quality", "description": "20 shafts out of spec"},
        ).json()
        did = disp["id"]
        assert client.get(f"/api/v1/quality/disputes/{did}", headers=oh).status_code == 404
        assert client.post(f"/api/v1/quality/disputes/{did}/responses", headers=sh, json={"message": "We will replace the 20 units"}).status_code == 201
        assert client.post(f"/api/v1/quality/disputes/{did}/proposals", headers=sh, json={"resolution_type": "replacement", "details": "Replace batch"}).status_code == 201
        resolved = client.post(f"/api/v1/quality/disputes/{did}/resolve", headers=bh, json={"resolution_type": "replacement", "final_resolution": "Agreed on replacement"}).json()
        assert resolved["status"] == "resolved"

        # 8. Traceability & Scorecard reflect real records
        trace = client.get(f"/api/v1/quality/traceability/{batch_id}", headers=bh).json()
        assert len(trace["inspections"]) == 1
        assert len(trace["ncrs"]) == 1
        assert len(trace["quarantines"]) == 1

        sc1 = client.get(f"/api/v1/quality/suppliers/{sup_org}/scorecard", headers=bh).json()
        assert sc1["data_status"] == "available"
        assert sc1["total_inspections"] == 1
        assert sc1["failed_inspections"] == 1
        assert sc1["defect_rate_percent"] == 100.0
        assert sc1["critical_ncr_count"] == 1
    finally:
        app.dependency_overrides.clear()
