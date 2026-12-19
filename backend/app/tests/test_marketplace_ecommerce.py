"""Automated tests for the Industrial B2B Marketplace, Universal Buyer/Seller Cart, Multi-Seller Checkout & Email Adapter."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-marketplace"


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

    def delete(self) -> "_Q":
        self._op = "delete"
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
        if self._op == "delete":
            kept = [r for r in rows if not all(r.get(k) == v for k, v in self._filters)]
            removed = [r for r in rows if all(r.get(k) == v for k, v in self._filters)]
            self._db[self._table] = kept
            return _R(removed)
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
            "products": [],
            "delivery_addresses": [],
            "marketplace_carts": [],
            "marketplace_cart_items": [],
            "marketplace_checkout_groups": [],
            "purchase_orders": [],
            "sales_orders": [],
            "order_items": [],
            "order_status_events": [],
            "rfqs": [],
            "rfq_items": [],
            "rfq_invitations": [],
            "business_notifications": [],
            "email_notification_logs": [],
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


def test_universal_buyer_seller_marketplace_cart_checkout_and_rfq() -> None:
    db = _DB()
    org_a, org_b = str(uuid.uuid4()), str(uuid.uuid4())
    uid_a, uid_b = str(uuid.uuid4()), str(uuid.uuid4())
    steel_id, motor_id, rfq_only_id = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())

    db.db["organizations"] = [{"id": org_a, "name": "Apex Steel"}, {"id": org_b, "name": "Nova Motors"}]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": org_a, "user_id": uid_a, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": org_b, "user_id": uid_b, "role": "owner"},
    ]
    db.db["products"] = [
        {"id": steel_id, "organization_id": org_a, "name": "Steel Rod 12mm", "price": 500, "tax_rate": 18, "currency": "INR", "available_quantity": 20, "status": "published", "purchase_method": "both"},
        {"id": motor_id, "organization_id": org_b, "name": "Industrial Motor 5HP", "price": 12000, "tax_rate": 18, "currency": "INR", "available_quantity": 5, "status": "published", "purchase_method": "direct_purchase"},
        {"id": rfq_only_id, "organization_id": org_a, "name": "Custom Turbine", "price": None, "tax_rate": 0, "currency": "INR", "available_quantity": 10, "status": "published", "purchase_method": "rfq"},
    ]

    ah = {"Authorization": f"Bearer {_token(uid_a, 'a@apex.in')}"}
    bh = {"Authorization": f"Bearer {_token(uid_b, 'b@nova.in')}"}
    client = _client(db)
    try:
        # 1. Company A does NOT see own steel products; sees Company B's motor
        a_mkt = client.get("/api/v1/marketplace/products", headers=ah).json()
        assert [p["id"] for p in a_mkt] == [motor_id]

        # 2. Company B sees Company A's steel & custom turbine
        b_mkt = client.get("/api/v1/marketplace/products", headers=bh).json()
        assert {p["id"] for p in b_mkt} == {steel_id, rfq_only_id}

        # 3. Self-purchase & RFQ-only cart add rejected (400)
        assert client.post("/api/v1/marketplace/cart/items", headers=ah, json={"product_id": steel_id, "quantity": 1}).status_code == 400
        assert client.post("/api/v1/marketplace/cart/items", headers=bh, json={"product_id": rfq_only_id, "quantity": 1}).status_code == 400

        # 4. Oversell rejected (400)
        assert client.post("/api/v1/marketplace/cart/items", headers=bh, json={"product_id": steel_id, "quantity": 999}).status_code == 400

        # 5. Company B adds 10 Steel Rods to cart, saves address & checks out
        cart = client.post("/api/v1/marketplace/cart/items", headers=bh, json={"product_id": steel_id, "quantity": 10})
        assert cart.status_code == 201
        assert cart.json()["subtotal"] == 5000.0
        assert cart.json()["tax_total"] == 900.0
        assert cart.json()["estimated_total"] == 5900.0

        addr = client.post(
            "/api/v1/marketplace/addresses",
            headers=bh,
            json={"recipient_name": "Nova Plant", "phone": "9876543210", "street_address": "MIDC Plot 9", "city": "Pune", "state": "MH", "pin_code": "411001"},
        ).json()

        chk = client.post("/api/v1/marketplace/checkout", headers=bh, json={"delivery_address_id": addr["id"]})
        assert chk.status_code == 201
        body = chk.json()
        assert body["payment_status"] == "unpaid"
        assert len(body["orders"]) == 1
        assert body["orders"][0]["po_number"] == "PO-0001"
        assert body["orders"][0]["so_number"] == "SO-0001"

        # Stock decremented safely: 20 - 10 = 10
        assert db.db["products"][0]["available_quantity"] == 10.0
        # Cart cleared
        assert client.get("/api/v1/marketplace/cart", headers=bh).json()["items"] == []
        # In-app notification created & email honestly logged as not_configured
        assert len(db.db["business_notifications"]) == 1
        assert db.db["email_notification_logs"][0]["status"] == "not_configured"

        # 6. Universal buyer & seller: Company A simultaneously buys Motor from Company B!
        addr_a = client.post(
            "/api/v1/marketplace/addresses",
            headers=ah,
            json={"recipient_name": "Apex Plant", "phone": "9123456789", "street_address": "Sector 5", "city": "Mumbai", "state": "MH", "pin_code": "400001"},
        ).json()
        client.post("/api/v1/marketplace/cart/items", headers=ah, json={"product_id": motor_id, "quantity": 1})
        chk_a = client.post("/api/v1/marketplace/checkout", headers=ah, json={"delivery_address_id": addr_a["id"]})
        assert chk_a.status_code == 201

        # 7. Company B submits RFQ for RFQ-only product
        rfq = client.post("/api/v1/marketplace/rfq", headers=bh, json={"product_id": rfq_only_id, "quantity": 2, "specifications": "Custom 200kW"})
        assert rfq.status_code == 201
        assert rfq.json()["status"] == "open"
    finally:
        app.dependency_overrides.clear()
