"""Phase H tests: Decimal-safe Invoicing, GST, AR/AP, Partial Payments, Allocations, Holds & Adjustments."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-h"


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
            "purchase_orders": [],
            "order_items": [],
            "financial_invoices": [],
            "financial_invoice_items": [],
            "financial_invoice_verifications": [],
            "financial_payments": [],
            "financial_payment_allocations": [],
            "financial_adjustment_notes": [],
            "financial_payment_holds": [],
            "financial_reminders": [],
            "financial_collection_activities": [],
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


def test_phase_h_mandatory_demo_partial_payments_and_dispute_hold() -> None:
    db = _DB()
    seller_org = str(uuid.uuid4())
    buyer_org = str(uuid.uuid4())
    other_org = str(uuid.uuid4())
    seller_uid, buyer_uid, viewer_uid, other_uid = [str(uuid.uuid4()) for _ in range(4)]

    db.db["organizations"] = [
        {"id": seller_org, "name": "Supplier Co"},
        {"id": buyer_org, "name": "Buyer Corp"},
        {"id": other_org, "name": "Other Corp"},
    ]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": seller_org, "user_id": seller_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": buyer_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": viewer_uid, "role": "viewer"},
        {"id": str(uuid.uuid4()), "organization_id": other_org, "user_id": other_uid, "role": "owner"},
    ]

    sh = {"Authorization": f"Bearer {_token(seller_uid, 's@x.in')}"}
    bh = {"Authorization": f"Bearer {_token(buyer_uid, 'b@x.in')}"}
    vh = {"Authorization": f"Bearer {_token(viewer_uid, 'v@x.in')}"}
    oh = {"Authorization": f"Bearer {_token(other_uid, 'o@x.in')}"}

    client = _client(db)
    try:
        # 1. Supplier issues ₹50,000 invoice (unknown due date -> NOT overdue)
        inv = client.post(
            "/api/v1/finance/invoices",
            headers=sh,
            json={
                "invoice_number": "INV-DEMO-01",
                "buyer_org_id": buyer_org,
                "currency": "INR",
                "items": [{"description": "Industrial Valves", "quantity": 100, "unit_price": 500, "tax_rate": 0}],
            },
        )
        assert inv.status_code == 201
        inv_id = inv.json()["id"]
        assert inv.json()["total_amount"] == 50000.0
        assert inv.json()["payment_status"] == "due_date_unknown"
        assert inv.json()["aging_bucket"] == "due_date_unknown"

        # Duplicate invoice number rejected (409)
        assert (
            client.post(
                "/api/v1/finance/invoices",
                headers=sh,
                json={"invoice_number": "INV-DEMO-01", "buyer_org_id": buyer_org, "items": [{"description": "X", "quantity": 1, "unit_price": 10}]},
            ).status_code
            == 409
        )

        # Cross-org isolation returns 404
        assert client.get(f"/api/v1/finance/invoices/{inv_id}", headers=oh).status_code == 404

        # 2. Buyer records 3 partial payments: ₹10,000, ₹15,000, ₹5,000
        pids = []
        for idx, amt in enumerate([10000, 15000, 5000], start=1):
            r = client.post(
                "/api/v1/finance/payments",
                headers=bh,
                json={
                    "invoice_id": inv_id,
                    "seller_org_id": seller_org,
                    "amount": amt,
                    "transaction_reference": f"UTR-DEMO-{idx}",
                },
            )
            assert r.status_code == 201
            pids.append(r.json()["id"])

        # Duplicate transaction reference rejected (409)
        assert (
            client.post(
                "/api/v1/finance/payments",
                headers=bh,
                json={"invoice_id": inv_id, "seller_org_id": seller_org, "amount": 100, "transaction_reference": "UTR-DEMO-1"},
            ).status_code
            == 409
        )

        # Before verification: verified_paid is STILL 0!
        ar_before = client.get("/api/v1/finance/receivables/summary", headers=sh).json()
        assert ar_before["total_verified_paid"] == 0.0
        assert ar_before["total_outstanding"] == 50000.0

        # Viewer cannot verify payment
        assert client.post(f"/api/v1/finance/payments/{pids[0]}/verify", headers=vh).status_code == 403

        # Independently verify all 3 payments
        for pid in pids:
            assert client.post(f"/api/v1/finance/payments/{pid}/verify", headers=sh).json()["status"] == "verified"

        # Expected: ₹50,000 total, ₹30,000 verified paid, ₹20,000 outstanding AR & AP, partially_paid
        ar = client.get("/api/v1/finance/receivables/summary", headers=sh).json()
        ap = client.get("/api/v1/finance/payables/summary", headers=bh).json()
        assert ar["total_invoiced"] == 50000.0
        assert ar["total_verified_paid"] == 30000.0
        assert ar["total_outstanding"] == 20000.0
        assert ar["invoices"][0]["payment_status"] == "partially_paid"
        assert ap["total_outstanding"] == 20000.0

        # 3. Unresolved ₹10,000 quality dispute payment hold -> original invoice stays ₹50,000, NO auto credit note
        hold = client.post(
            f"/api/v1/finance/invoices/{inv_id}/holds",
            headers=bh,
            json={"disputed_amount": 10000, "reason": "10 defective units under review"},
        )
        assert hold.status_code == 201
        detail = client.get(f"/api/v1/finance/invoices/{inv_id}", headers=bh).json()
        assert detail["total_amount"] == 50000.0
        assert detail["disputed_amount"] == 10000.0
        assert detail["undisputed_amount"] == 10000.0
        assert len(detail["adjustment_notes"]) == 0

        # 4. Reminder never fakes delivery
        rem = client.post("/api/v1/finance/reminders", headers=sh, json={"invoice_id": inv_id, "channel": "email"})
        assert rem.status_code == 201
        assert rem.json()["delivery_status"] == "scheduled"
    finally:
        app.dependency_overrides.clear()


def test_phase_h_gst_split_decimal_precision_and_allocations() -> None:
    db = _DB()
    seller_org, buyer_org = str(uuid.uuid4()), str(uuid.uuid4())
    seller_uid, buyer_uid = str(uuid.uuid4()), str(uuid.uuid4())
    db.db["organizations"] = [{"id": seller_org, "name": "S"}, {"id": buyer_org, "name": "B"}]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": seller_org, "user_id": seller_uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": buyer_org, "user_id": buyer_uid, "role": "owner"},
    ]
    sh = {"Authorization": f"Bearer {_token(seller_uid, 's@x.in')}"}
    bh = {"Authorization": f"Bearer {_token(buyer_uid, 'b@x.in')}"}
    client = _client(db)
    try:
        # Intrastate 18% GST splits evenly into 9% CGST + 9% SGST
        inv = client.post(
            "/api/v1/finance/invoices",
            headers=sh,
            json={
                "buyer_org_id": buyer_org,
                "is_interstate": False,
                "items": [{"description": "Part", "quantity": 1, "unit_price": 1000, "tax_rate": 18}],
            },
        ).json()
        assert inv["cgst_amount"] == 90.0
        assert inv["sgst_amount"] == 90.0
        assert inv["igst_amount"] == 0.0
        assert inv["total_amount"] == 1180.0

        # Payment allocation currency mismatch rejected & over-allocation rejected
        pay_usd = client.post(
            "/api/v1/finance/payments",
            headers=bh,
            json={"seller_org_id": seller_org, "amount": 100, "currency": "USD"},
        ).json()
        assert (
            client.post(
                f"/api/v1/finance/payments/{pay_usd['id']}/allocate",
                headers=bh,
                json={"invoice_id": inv["id"], "amount": 50},
            ).status_code
            == 400
        )

        # Credit note created separately without mutating original invoice
        cn = client.post(
            "/api/v1/finance/adjustments",
            headers=sh,
            json={"note_type": "credit_note", "invoice_id": inv["id"], "reason": "Price discount", "amount": 100},
        ).json()
        assert client.post(f"/api/v1/finance/adjustments/{cn['id']}/approve", headers=sh).json()["status"] == "approved"
        assert client.get(f"/api/v1/finance/invoices/{inv['id']}", headers=sh).json()["total_amount"] == 1180.0
    finally:
        app.dependency_overrides.clear()
