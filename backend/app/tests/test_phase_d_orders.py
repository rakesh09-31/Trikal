"""Phase D tests for Purchase Orders, Sales Orders, Amendments, Private Notes & Immutable Timeline."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-d"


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
            "quotation_awards": [],
            "purchase_orders": [],
            "sales_orders": [],
            "order_items": [],
            "order_status_events": [],
            "order_amendments": [],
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


def _seed(db: _DB) -> dict[str, str]:
    buyer_org = str(uuid.uuid4())
    sup_org = str(uuid.uuid4())
    other_org = str(uuid.uuid4())
    buyer_uid = str(uuid.uuid4())
    viewer_uid = str(uuid.uuid4())
    sup_uid = str(uuid.uuid4())
    other_uid = str(uuid.uuid4())
    award_id = str(uuid.uuid4())
    rfq_id = str(uuid.uuid4())
    quote_id = str(uuid.uuid4())

    db.db["organizations"] = [
        {"id": buyer_org, "name": "Apex Buyer Ltd"},
        {"id": sup_org, "name": "Prime Supplier Co"},
        {"id": other_org, "name": "Unrelated Corp"},
    ]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": buyer_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": viewer_uid, "role": "viewer"},
        {"id": str(uuid.uuid4()), "organization_id": sup_org, "user_id": sup_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": other_org, "user_id": other_uid, "role": "owner"},
    ]
    db.db["quotation_awards"] = [
        {
            "id": award_id,
            "rfq_id": rfq_id,
            "quotation_id": quote_id,
            "buyer_org_id": buyer_org,
            "supplier_org_id": sup_org,
            "accepted_snapshot": {
                "currency": "INR",
                "subtotal": 50000,
                "discount_amount": 0,
                "tax_amount": 9000,
                "shipping_charges": 1000,
                "total_amount": 60000,
                "payment_terms": "Net 30",
                "warranty_terms": "12 months",
                "items": [
                    {
                        "description": "Precision Gear",
                        "quantity": 100,
                        "unit": "pcs",
                        "unit_price": 500,
                        "tax_rate": 18,
                        "line_total": 50000,
                    }
                ],
            },
        }
    ]
    return {
        "buyer_org": buyer_org,
        "sup_org": sup_org,
        "other_org": other_org,
        "buyer_hdr": _token(buyer_uid, "buyer@example.com"),
        "viewer_hdr": _token(viewer_uid, "viewer@example.com"),
        "sup_hdr": _token(sup_uid, "sup@example.com"),
        "other_hdr": _token(other_uid, "other@example.com"),
        "award_id": award_id,
    }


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


def test_phase_d_po_so_lifecycle_amendments_and_isolation() -> None:
    db = _DB()
    ids = _seed(db)
    client = _client(db)
    try:
        buyer_h = {"Authorization": f"Bearer {ids['buyer_hdr']}"}
        viewer_h = {"Authorization": f"Bearer {ids['viewer_hdr']}"}
        sup_h = {"Authorization": f"Bearer {ids['sup_hdr']}"}
        other_h = {"Authorization": f"Bearer {ids['other_hdr']}"}

        # 1. Viewer cannot create PO
        r = client.post(f"/api/v1/purchase-orders/from-award/{ids['award_id']}", headers=viewer_h)
        assert r.status_code == 403

        # 2. Buyer creates PO from award snapshot
        r = client.post(f"/api/v1/purchase-orders/from-award/{ids['award_id']}", headers=buyer_h)
        assert r.status_code == 201
        po = r.json()
        po_id = po["id"]
        assert po["po_number"] == "PO-0001"
        assert po["status"] == "draft"
        assert po["total_amount"] == 60000
        assert len(po["items"]) == 1

        # 3. Duplicate award PO creation rejected with 409
        r = client.post(f"/api/v1/purchase-orders/from-award/{ids['award_id']}", headers=buyer_h)
        assert r.status_code == 409

        # 4. Inject private notes directly to verify stripping
        db.db["purchase_orders"][0]["buyer_internal_notes"] = "SECRET BUYER BUDGET"

        # 5. Issue PO -> automatically creates supplier Sales Order
        r = client.post(f"/api/v1/purchase-orders/{po_id}/issue", headers=buyer_h)
        assert r.status_code == 200
        issued = r.json()
        assert issued["status"] == "awaiting_supplier_confirmation"
        so = issued["sales_order"]
        assert so is not None
        assert so["so_number"] == "SO-0001"
        so_id = so["id"]

        # Inject supplier private note
        db.db["sales_orders"][0]["supplier_internal_notes"] = "SECRET SUPPLIER MARGIN"

        # 6. Private notes stripped across org boundary
        sup_po_view = client.get(f"/api/v1/purchase-orders/{po_id}", headers=sup_h)
        assert sup_po_view.status_code == 200
        assert "buyer_internal_notes" not in sup_po_view.json()

        buyer_po_view = client.get(f"/api/v1/purchase-orders/{po_id}", headers=buyer_h)
        assert buyer_po_view.status_code == 200
        assert buyer_po_view.json()["buyer_internal_notes"] == "SECRET BUYER BUDGET"
        assert "supplier_internal_notes" not in buyer_po_view.json()["sales_order"]

        # 7. Cross-org isolation returns 404
        assert client.get(f"/api/v1/purchase-orders/{po_id}", headers=other_h).status_code == 404
        assert client.get(f"/api/v1/sales-orders/{so_id}", headers=other_h).status_code == 404

        # 8. Buyer cannot accept own SO
        assert client.post(f"/api/v1/sales-orders/{so_id}/accept", json={}, headers=buyer_h).status_code == 403

        # 9. Supplier requests amendment -> buyer approves -> version increments & status confirmed
        r = client.post(
            f"/api/v1/orders/{po_id}/amendments",
            json={"reason": "Extend delivery by 5 days", "proposed_changes": {"payment_terms": "Net 45"}},
            headers=sup_h,
        )
        assert r.status_code == 201
        amend_id = r.json()["id"]
        assert r.json()["version_number"] == 2

        # Supplier cannot self-approve
        assert client.post(f"/api/v1/amendments/{amend_id}/approve", json={}, headers=sup_h).status_code == 403

        # Buyer approves amendment
        r = client.post(f"/api/v1/amendments/{amend_id}/approve", json={"note": "Approved"}, headers=buyer_h)
        assert r.status_code == 200
        assert r.json()["status"] == "approved"

        updated_po = client.get(f"/api/v1/purchase-orders/{po_id}", headers=buyer_h).json()
        assert updated_po["version_number"] == 2
        assert updated_po["payment_terms"] == "Net 45"
        assert updated_po["status"] == "confirmed"

        # 10. Immutable timeline records full lifecycle
        tl = client.get(f"/api/v1/orders/{po_id}/timeline", headers=buyer_h)
        assert tl.status_code == 200
        actions = [e["action"] for e in tl.json()]
        assert actions == [
            "order.created",
            "order.issued",
            "order.amendment_requested",
            "order.amendment_approved",
        ]
    finally:
        app.dependency_overrides.clear()


def test_phase_d_supplier_accept_and_reject_with_reason() -> None:
    db = _DB()
    ids = _seed(db)
    client = _client(db)
    try:
        buyer_h = {"Authorization": f"Bearer {ids['buyer_hdr']}"}
        sup_h = {"Authorization": f"Bearer {ids['sup_hdr']}"}

        po = client.post(f"/api/v1/purchase-orders/from-award/{ids['award_id']}", headers=buyer_h).json()
        issued = client.post(f"/api/v1/purchase-orders/{po['id']}/issue", headers=buyer_h).json()
        so_id = issued["sales_order"]["id"]

        # Supplier accepts SO
        r = client.post(
            f"/api/v1/sales-orders/{so_id}/accept",
            json={"supplier_remarks": "Confirmed stock ready"},
            headers=sup_h,
        )
        assert r.status_code == 200
        assert r.json()["status"] == "accepted"

        # Cannot reject after acceptance
        assert (
            client.post(f"/api/v1/sales-orders/{so_id}/reject", json={"reason": "Too late"}, headers=sup_h).status_code
            == 400
        )

        # Buyer cancels PO -> SO stays synchronized
        r = client.post(
            f"/api/v1/purchase-orders/{po['id']}/cancel",
            json={"reason": "Project deferred"},
            headers=buyer_h,
        )
        assert r.status_code == 200
        assert r.json()["status"] == "cancelled"
        assert r.json()["sales_order"]["status"] == "cancelled"
    finally:
        app.dependency_overrides.clear()
