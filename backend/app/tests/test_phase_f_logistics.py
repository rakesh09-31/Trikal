"""Phase F tests: Dispatches, Shipments, Assignments, Tracking, GPS, Delivery, POD & Goods Receipts."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-f"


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
            "purchase_orders": [],
            "sales_orders": [],
            "order_items": [],
            "order_status_events": [],
            "dispatches": [],
            "dispatch_items": [],
            "shipments": [],
            "shipment_assignments": [],
            "shipment_events": [],
            "shipment_locations": [],
            "delivery_attempts": [],
            "delivery_records": [],
            "proof_of_delivery_documents": [],
            "goods_receipts": [],
            "goods_receipt_items": [],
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


def test_phase_f_dispatch_shipment_tracking_pod_and_goods_receipt() -> None:
    db = _DB()
    buyer_org = str(uuid.uuid4())
    sup_org = str(uuid.uuid4())
    carrier_org = str(uuid.uuid4())
    other_org = str(uuid.uuid4())
    buyer_uid, sup_uid, carrier_uid, other_uid = [str(uuid.uuid4()) for _ in range(4)]
    po_id = str(uuid.uuid4())
    so_id = str(uuid.uuid4())
    prod_id = str(uuid.uuid4())
    buyer_wh = str(uuid.uuid4())

    db.db["organizations"] = [
        {"id": buyer_org, "name": "Buyer Corp"},
        {"id": sup_org, "name": "Supplier Co"},
        {"id": carrier_org, "name": "FastMove Logistics"},
        {"id": other_org, "name": "Unrelated Org"},
    ]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": buyer_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": sup_org, "user_id": sup_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": carrier_org, "user_id": carrier_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": other_org, "user_id": other_uid, "role": "owner"},
    ]
    db.db["purchase_orders"] = [{"id": po_id, "buyer_org_id": buyer_org, "supplier_org_id": sup_org, "status": "accepted"}]
    db.db["sales_orders"] = [{"id": so_id, "purchase_order_id": po_id, "buyer_org_id": buyer_org, "supplier_org_id": sup_org, "status": "accepted"}]
    db.db["order_items"] = [{"id": str(uuid.uuid4()), "purchase_order_id": po_id, "description": "Valve", "quantity": 100}]
    db.db["products"] = [{"id": prod_id, "organization_id": buyer_org, "sku": "V-01", "name": "Valve", "available_quantity": 0}]
    db.db["warehouses"] = [{"id": buyer_wh, "organization_id": buyer_org, "code": "BWH1", "name": "Buyer WH"}]

    bh = {"Authorization": f"Bearer {_token(buyer_uid, 'b@x.in')}"}
    sh = {"Authorization": f"Bearer {_token(sup_uid, 's@x.in')}"}
    ch = {"Authorization": f"Bearer {_token(carrier_uid, 'c@x.in')}"}
    oh = {"Authorization": f"Bearer {_token(other_uid, 'o@x.in')}"}

    client = _client(db)
    try:
        # 1. Partial dispatch of 60 units
        r = client.post(
            "/api/v1/logistics/dispatches",
            headers=sh,
            json={"purchase_order_id": po_id, "sales_order_id": so_id, "items": [{"description": "Valve", "quantity": 60}]},
        )
        assert r.status_code == 201
        d1_id = r.json()["id"]

        # 2. Excess dispatch (50 more > remaining 40) rejected with 400
        assert (
            client.post(
                "/api/v1/logistics/dispatches",
                headers=sh,
                json={"purchase_order_id": po_id, "items": [{"description": "Valve", "quantity": 50}]},
            ).status_code
            == 400
        )

        # 3. Pack and dispatch updates PO/SO status to 'dispatched'
        assert client.post(f"/api/v1/logistics/dispatches/{d1_id}/pack", headers=sh).json()["status"] == "packed"
        assert client.post(f"/api/v1/logistics/dispatches/{d1_id}/dispatch", headers=sh).json()["status"] == "dispatched"
        assert db.db["purchase_orders"][0]["status"] == "dispatched"

        # 4. Create shipment & verify no fake GPS tracking
        s = client.post(
            "/api/v1/logistics/shipments",
            headers=sh,
            json={"dispatch_id": d1_id, "transport_mode": "road", "origin": "Pune", "destination": "Mumbai"},
        ).json()
        sid = s["id"]
        tr = client.get(f"/api/v1/logistics/shipments/{sid}/tracking", headers=sh).json()
        assert tr["live_tracking_available"] is False
        assert tr["latest_location"] is None

        # 5. Assign carrier, reject once with reason, re-assign and accept
        client.post(f"/api/v1/logistics/shipments/{sid}/assign", headers=sh, json={"carrier_org_id": carrier_org})
        assert client.post(f"/api/v1/logistics/shipments/{sid}/reject", headers=ch, json={"reason": "Vehicle unavailable"}).status_code == 200
        assert client.get(f"/api/v1/logistics/shipments/{sid}", headers=oh).status_code == 404
        client.post(f"/api/v1/logistics/shipments/{sid}/assign", headers=sh, json={"carrier_org_id": carrier_org})
        assert client.post(f"/api/v1/logistics/shipments/{sid}/accept", headers=ch).json()["status"] == "assigned"

        # 6. Manual tracking event & invalid GPS rejected with 422
        ev = client.post(
            f"/api/v1/logistics/shipments/{sid}/events",
            headers=ch,
            json={"event_type": "in_transit", "description": "Departed Pune hub", "event_source": "logistics_provider"},
        )
        assert ev.status_code == 201
        assert (
            client.post(
                f"/api/v1/logistics/shipments/{sid}/locations",
                headers=ch,
                json={"latitude": 200.0, "longitude": 73.0},
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/api/v1/logistics/shipments/{sid}/locations",
                headers=ch,
                json={"latitude": 18.5204, "longitude": 73.8567, "source": "gps_device"},
            ).status_code
            == 201
        )
        assert client.get(f"/api/v1/logistics/shipments/{sid}/tracking", headers=bh).json()["live_tracking_available"] is True

        # 7. Failed delivery requires reason
        assert (
            client.post(
                f"/api/v1/logistics/shipments/{sid}/delivery-attempts",
                headers=ch,
                json={"outcome": "failed"},
            ).status_code
            == 400
        )

        # 8. Partial delivery (40 of 60) -> shipment & PO marked partially_delivered
        del_r = client.post(
            f"/api/v1/logistics/shipments/{sid}/deliver",
            headers=ch,
            json={"delivered_quantity": 40, "receiver_name": "Store Manager"},
        )
        assert del_r.status_code == 201
        assert del_r.json()["remaining_quantity"] == 20.0
        assert db.db["purchase_orders"][0]["status"] == "partially_delivered"

        # 9. POD always starts unverified
        pod = client.post(
            f"/api/v1/logistics/shipments/{sid}/proof-of-delivery",
            headers=ch,
            json={"doc_type": "delivery_receipt", "filename": "signed_pod.pdf"},
        )
        assert pod.status_code == 201
        assert pod.json()["verification_status"] == "unverified"

        # 10. Buyer goods receipt with 35 good & 5 damaged -> ONLY 35 added to available inventory
        gr = client.post(
            "/api/v1/goods-receipts",
            headers=bh,
            json={
                "shipment_id": sid,
                "warehouse_id": buyer_wh,
                "items": [{"product_id": prod_id, "description": "Valve", "received_qty": 35, "damaged_qty": 5}],
            },
        )
        assert gr.status_code == 201
        gr_id = gr.json()["id"]
        confirmed = client.post(f"/api/v1/goods-receipts/{gr_id}/confirm", headers=bh).json()
        assert confirmed["status"] == "received_with_discrepancies"
        assert db.db["inventory_balances"][0]["available_qty"] == 35.0
        assert db.db["purchase_orders"][0]["status"] == "goods_received"
    finally:
        app.dependency_overrides.clear()
