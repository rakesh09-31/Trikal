"""Phase B tests for Product Catalog, Services, Warehouses, Inventory Movements & RBAC."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-b"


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
            "business_profiles": [],
            "product_categories": [],
            "products": [],
            "services": [],
            "warehouses": [],
            "inventory_balances": [],
            "inventory_movements": [],
        }

    def table(self, name: str) -> _Q:
        return _Q(self.db, name)


def _jwt(uid: str, email: str) -> str:
    return jwt.encode(
        {"sub": uid, "email": email, "aud": "authenticated", "exp": int((datetime.now(timezone.utc) + timedelta(minutes=30)).timestamp())},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def _settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-anon",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )


def test_phase_b_products_services_inventory_and_isolation() -> None:
    fake_db = _DB()
    app.dependency_overrides[get_settings] = _settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        uid_a = str(uuid.uuid4())
        uid_viewer = str(uuid.uuid4())
        tok_a = {"Authorization": f"Bearer {_jwt(uid_a, 'a@abc.in')}"}
        tok_b = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 'b@xyz.in')}"}
        tok_viewer = {"Authorization": f"Bearer {_jwt(uid_viewer, 'v@abc.in')}"}

        org_a = client.post("/api/v1/organizations/bootstrap", headers=tok_a, json={"organization_name": "ABC Manufacturing"}).json()["organization"]["organization_id"]
        client.post("/api/v1/organizations/bootstrap", headers=tok_b, json={"organization_name": "XYZ Industries"})
        fake_db.db["organization_members"].append(
            {"id": str(uuid.uuid4()), "organization_id": org_a, "user_id": uid_viewer, "role": "viewer"}
        )

        # Viewer RBAC denied
        assert client.post("/api/v1/products", headers=tok_viewer, json={"sku": "X", "name": "Nope"}).status_code == 403

        # Create published & draft products
        p1 = client.post(
            "/api/v1/products",
            headers=tok_a,
            json={"sku": "CNC-001", "name": "CNC Steel Shaft", "industry": "Manufacturing", "price": 500, "status": "published"},
        )
        assert p1.status_code == 201
        p1_id = p1.json()["id"]

        # Duplicate SKU rejected
        assert client.post("/api/v1/products", headers=tok_a, json={"sku": "CNC-001", "name": "Dup"}).status_code == 409

        p2 = client.post("/api/v1/products", headers=tok_a, json={"sku": "DRAFT-1", "name": "Internal Draft", "status": "draft"})
        assert p2.status_code == 201
        p2_id = p2.json()["id"]

        # Org B sees published product ONLY (not draft)
        pub_b = client.get("/api/v1/products", headers=tok_b).json()
        assert len(pub_b) == 1
        assert pub_b[0]["id"] == p1_id
        assert client.get(f"/api/v1/products/{p2_id}", headers=tok_b).status_code == 404

        # Service creation & discovery
        svc = client.post("/api/v1/services", headers=tok_a, json={"name": "Precision Machining", "starting_price": 2000, "status": "published"})
        assert svc.status_code == 201
        assert len(client.get("/api/v1/services", headers=tok_b).json()) == 1

        # Create two warehouses
        w1 = client.post("/api/v1/warehouses", headers=tok_a, json={"code": "WH-1", "name": "Pune Plant"}).json()["id"]
        w2 = client.post("/api/v1/warehouses", headers=tok_a, json={"code": "WH-2", "name": "Mumbai Hub"}).json()["id"]

        # Receive 100 units into WH-1
        r_rec = client.post("/api/v1/inventory/receive", headers=tok_a, json={"product_id": p1_id, "warehouse_id": w1, "quantity": 100, "reference_note": "Opening stock"})
        assert r_rec.status_code == 200
        assert r_rec.json()["available_qty"] == 100

        # Negative stock prevention: dispatching 150 fails
        assert client.post("/api/v1/inventory/dispatch", headers=tok_a, json={"product_id": p1_id, "warehouse_id": w1, "quantity": 150}).status_code == 400

        # Reserve 30 -> 70 available, 30 reserved
        r_res = client.post("/api/v1/inventory/reserve", headers=tok_a, json={"product_id": p1_id, "warehouse_id": w1, "quantity": 30})
        assert r_res.status_code == 200
        assert r_res.json() == {"available_qty": 70, "reserved_qty": 30}

        # Release 10 -> 80 available, 20 reserved
        r_rel = client.post("/api/v1/inventory/release", headers=tok_a, json={"product_id": p1_id, "warehouse_id": w1, "quantity": 10})
        assert r_rel.status_code == 200
        assert r_rel.json() == {"available_qty": 80, "reserved_qty": 20}

        # Transfer 25 from WH-1 to WH-2 -> WH-1=55, WH-2=25
        r_tr = client.post("/api/v1/inventory/transfer", headers=tok_a, json={"product_id": p1_id, "source_warehouse_id": w1, "target_warehouse_id": w2, "quantity": 25})
        assert r_tr.status_code == 200
        assert r_tr.json() == {"source_available": 55, "target_available": 25}

        # Adjust WH-2 to 24
        r_adj = client.post("/api/v1/inventory/adjust", headers=tok_a, json={"product_id": p1_id, "warehouse_id": w2, "new_available_qty": 24, "reference_note": "Cycle count"})
        assert r_adj.status_code == 200
        assert r_adj.json()["available_qty"] == 24

        # Movement history recorded every operation (receive, reserve, release, transfer_out, transfer_in, adjust = 6)
        movs = client.get("/api/v1/inventory/movements", headers=tok_a).json()
        assert len(movs) == 6

        # Cross-org inventory isolation: Org B sees zero balances and cannot dispatch Org A's stock
        assert len(client.get("/api/v1/inventory", headers=tok_b).json()) == 0
        assert client.post("/api/v1/inventory/dispatch", headers=tok_b, json={"product_id": p1_id, "warehouse_id": w1, "quantity": 1}).status_code == 404
    finally:
        app.dependency_overrides.clear()
