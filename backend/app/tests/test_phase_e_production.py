"""Phase E tests: Production Orders, BOM versioning, MRP, Inventory Integration, Stages, Batches, QC & Procurement."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-e"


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
            "sales_orders": [],
            "bills_of_materials": [],
            "bom_versions": [],
            "bom_components": [],
            "production_orders": [],
            "production_batches": [],
            "production_stages": [],
            "production_stage_events": [],
            "material_requirements": [],
            "material_consumption": [],
            "production_output_records": [],
            "production_quality_handoffs": [],
            "procurement_requests": [],
            "procurement_request_items": [],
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


def _seed(db: _DB) -> dict[str, str]:
    org = str(uuid.uuid4())
    other_org = str(uuid.uuid4())
    owner_uid = str(uuid.uuid4())
    viewer_uid = str(uuid.uuid4())
    other_uid = str(uuid.uuid4())
    fg_id = str(uuid.uuid4())
    rm_id = str(uuid.uuid4())
    wh_id = str(uuid.uuid4())
    so_accepted = str(uuid.uuid4())
    so_pending = str(uuid.uuid4())

    db.db["organizations"] = [{"id": org, "name": "Apex Mfg"}, {"id": other_org, "name": "Other Corp"}]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "user_id": owner_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": org, "user_id": viewer_uid, "role": "viewer"},
        {"id": str(uuid.uuid4()), "organization_id": other_org, "user_id": other_uid, "role": "owner"},
    ]
    db.db["products"] = [
        {"id": fg_id, "organization_id": org, "sku": "FG-01", "name": "Gearbox Assembly", "available_quantity": 0},
        {"id": rm_id, "organization_id": org, "sku": "RM-01", "name": "Steel Shaft", "available_quantity": 150},
    ]
    db.db["warehouses"] = [{"id": wh_id, "organization_id": org, "code": "WH1", "name": "Main Plant"}]
    db.db["inventory_balances"] = [
        {
            "id": str(uuid.uuid4()),
            "organization_id": org,
            "product_id": rm_id,
            "warehouse_id": wh_id,
            "available_qty": 150,
            "reserved_qty": 0,
            "damaged_qty": 0,
            "in_transit_qty": 0,
        }
    ]
    db.db["sales_orders"] = [
        {"id": so_accepted, "supplier_org_id": org, "status": "accepted"},
        {"id": so_pending, "supplier_org_id": org, "status": "awaiting_supplier_confirmation"},
    ]
    return {
        "org": org,
        "fg_id": fg_id,
        "rm_id": rm_id,
        "wh_id": wh_id,
        "so_accepted": so_accepted,
        "so_pending": so_pending,
        "owner_h": _token(owner_uid, "owner@apex.in"),
        "viewer_h": _token(viewer_uid, "viewer@apex.in"),
        "other_h": _token(other_uid, "other@corp.in"),
    }


def test_phase_e_production_bom_mrp_inventory_and_isolation() -> None:
    db = _DB()
    ids = _seed(db)
    client = _client(db)
    try:
        oh = {"Authorization": f"Bearer {ids['owner_h']}"}
        vh = {"Authorization": f"Bearer {ids['viewer_h']}"}
        xh = {"Authorization": f"Bearer {ids['other_h']}"}

        # 1. Create BOM v1 (2 Steel Shafts per Gearbox, 10% wastage)
        r = client.post(
            "/api/v1/production/boms",
            headers=oh,
            json={
                "product_id": ids["fg_id"],
                "name": "Gearbox BOM",
                "components": [
                    {"material_product_id": ids["rm_id"], "quantity_per_unit": 2, "unit": "pcs", "wastage_percent": 10}
                ],
            },
        )
        assert r.status_code == 201
        bom_id = r.json()["id"]
        v1_id = r.json()["versions"][0]["id"]

        # 2. Cannot create production order from unaccepted SO
        r = client.post(
            "/api/v1/production/orders",
            headers=oh,
            json={"sales_order_id": ids["so_pending"], "product_id": ids["fg_id"], "required_quantity": 100},
        )
        assert r.status_code == 400

        # 3. Viewer RBAC denied
        assert (
            client.post(
                "/api/v1/production/orders",
                headers=vh,
                json={"product_id": ids["fg_id"], "required_quantity": 10},
            ).status_code
            == 403
        )

        # 4. Create production order from accepted SO -> locks BOM v1 & calculates MRP
        r = client.post(
            "/api/v1/production/orders",
            headers=oh,
            json={
                "sales_order_id": ids["so_accepted"],
                "product_id": ids["fg_id"],
                "bom_version_id": v1_id,
                "warehouse_id": ids["wh_id"],
                "required_quantity": 100,
                "expected_completion_date": "2020-01-01",  # intentionally overdue to test delayed KPI
            },
        )
        assert r.status_code == 201
        po_id = r.json()["id"]
        assert r.json()["production_number"] == "PR-0001"
        assert db.db["bom_versions"][0]["is_locked"] is True

        # Add BOM v2 preserves v1
        r = client.post(
            f"/api/v1/production/boms/{bom_id}/versions",
            headers=oh,
            json={"notes": "Updated spec", "components": []},
        )
        assert r.status_code == 201
        assert r.json()["version_number"] == 2

        # 5. MRP: 100 * 2 * 1.10 = 220 required; 150 available -> 70 shortage
        mats = client.get(f"/api/v1/production/orders/{po_id}/materials", headers=oh).json()
        assert mats[0]["required_qty"] == 220.0
        assert mats[0]["shortage_qty"] == 70.0

        # 6. Reserve -> Release -> Consume via existing inventory movement engine
        assert client.post(
            f"/api/v1/production/orders/{po_id}/materials/reserve",
            headers=oh,
            json={"material_product_id": ids["rm_id"], "warehouse_id": ids["wh_id"], "quantity": 100},
        ).status_code == 200
        assert client.post(
            f"/api/v1/production/orders/{po_id}/materials/release",
            headers=oh,
            json={"material_product_id": ids["rm_id"], "warehouse_id": ids["wh_id"], "quantity": 20},
        ).status_code == 200
        assert client.post(
            f"/api/v1/production/orders/{po_id}/materials/consume",
            headers=oh,
            json={"material_product_id": ids["rm_id"], "warehouse_id": ids["wh_id"], "quantity": 30},
        ).status_code == 200
        assert len(db.db["inventory_movements"]) == 3
        assert len(db.db["material_consumption"]) == 1

        # 7. Invalid complete before start -> 400
        assert client.post(f"/api/v1/production/orders/{po_id}/complete", headers=oh, json={}).status_code == 400

        # 8. Start -> Stage completed does NOT auto-complete order
        assert client.post(f"/api/v1/production/orders/{po_id}/start", headers=oh).json()["status"] == "in_progress"
        st = client.post(
            f"/api/v1/production/orders/{po_id}/stages",
            headers=oh,
            json={"stage_name": "Cutting", "sequence_order": 1},
        ).json()
        client.patch(f"/api/v1/production/stages/{st['id']}", headers=oh, json={"status": "completed", "quantity_processed": 100})
        assert client.get(f"/api/v1/production/orders/{po_id}", headers=oh).json()["status"] == "in_progress"

        # 9. Batch + Quality handoff (stays 'requested', never auto-passed)
        batch = client.post(
            "/api/v1/production/batches",
            headers=oh,
            json={"production_order_id": po_id, "planned_quantity": 50},
        ).json()
        qc = client.post(
            f"/api/v1/production/orders/{po_id}/quality-handoff",
            headers=oh,
            json={"batch_id": batch["id"], "quantity_submitted": 50},
        )
        assert qc.status_code == 201
        assert qc.json()["status"] == "requested"

        # 10. Dashboard summary flags delayed & shortage accurately
        summary = client.get("/api/v1/production/summary", headers=oh).json()
        assert summary["total_orders"] == 1
        assert summary["active_orders"] == 1
        assert summary["delayed_orders"] == 1
        assert summary["material_shortages"] == 1

        # 11. Complete order receives finished goods into inventory
        done = client.post(
            f"/api/v1/production/orders/{po_id}/complete",
            headers=oh,
            json={"completed_quantity": 100, "rejected_quantity": 2},
        )
        assert done.status_code == 200
        assert done.json()["status"] == "completed"
        assert len(db.db["production_output_records"]) == 1

        # 12. Cross-org isolation returns 404
        assert client.get(f"/api/v1/production/orders/{po_id}", headers=xh).status_code == 404
        assert client.get(f"/api/v1/production/boms/{bom_id}", headers=xh).status_code == 404

        # 13. Internal procurement request lifecycle
        pr = client.post(
            "/api/v1/procurement/requests",
            headers=oh,
            json={
                "request_type": "raw_material",
                "department": "Production",
                "production_order_id": po_id,
                "items": [{"product_id": ids["rm_id"], "description": "Steel Shaft shortage", "quantity": 70}],
            },
        )
        assert pr.status_code == 201
        pr_id = pr.json()["id"]
        assert client.post(f"/api/v1/procurement/requests/{pr_id}/submit", headers=oh).json()["status"] == "submitted"
        assert client.post(f"/api/v1/procurement/requests/{pr_id}/approve", headers=vh).status_code == 403
        assert client.post(f"/api/v1/procurement/requests/{pr_id}/approve", headers=oh).json()["status"] == "approved"
    finally:
        app.dependency_overrides.clear()
