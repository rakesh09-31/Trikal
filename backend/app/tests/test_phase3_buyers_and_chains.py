"""Phase 3 tests for Buyers (Counterparties), Transaction Chains, and Dashboard Summary."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase3-tests"


class _FakeResult:
    def __init__(self, data: Any) -> None:
        self.data = data


class _FakeQuery:
    def __init__(self, db: dict[str, list[dict[str, Any]]], table: str) -> None:
        self._db = db
        self._table = table
        self._op = "select"
        self._filters: list[tuple[str, Any]] = []
        self._payload: dict[str, Any] | None = None

    def select(self, *_args: Any) -> "_FakeQuery":
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> "_FakeQuery":
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload: dict[str, Any]) -> "_FakeQuery":
        self._op = "update"
        self._payload = payload
        return self

    def delete(self) -> "_FakeQuery":
        self._op = "delete"
        return self

    def eq(self, col: str, val: Any) -> "_FakeQuery":
        self._filters.append((col, val))
        return self

    def execute(self) -> _FakeResult:
        rows = self._db.setdefault(self._table, [])
        now = datetime.now(timezone.utc).isoformat()
        if self._op == "insert" and self._payload is not None:
            rec = dict(self._payload)
            rec.setdefault("id", str(uuid.uuid4()))
            rec.setdefault("created_at", now)
            rec.setdefault("updated_at", now)
            rows.append(rec)
            return _FakeResult([rec])

        if self._op == "update" and self._payload is not None:
            updated: list[dict[str, Any]] = []
            for r in rows:
                if all(r.get(k) == v for k, v in self._filters):
                    r.update(self._payload)
                    r["updated_at"] = now
                    updated.append(dict(r))
            return _FakeResult(updated)

        if self._op == "delete":
            self._db[self._table] = [
                r for r in rows if not all(r.get(k) == v for k, v in self._filters)
            ]
            return _FakeResult([])

        matched = [dict(r) for r in rows if all(r.get(k) == v for k, v in self._filters)]
        if self._table == "organization_members":
            orgs = {o["id"]: o for o in self._db.get("organizations", [])}
            for m in matched:
                m["organizations"] = orgs.get(m["organization_id"])
        return _FakeResult(matched)


class _FakeRpc:
    def __init__(self, value: Any) -> None:
        self._value = value

    def execute(self) -> _FakeResult:
        return _FakeResult(self._value)


class _FakeSupabase:
    def __init__(self) -> None:
        self.db: dict[str, list[dict[str, Any]]] = {
            "organizations": [],
            "organization_members": [],
            "counterparties": [],
            "transaction_chains": [],
            "audit_logs": [],
        }
        self._counters: dict[str, int] = {}

    def table(self, name: str) -> _FakeQuery:
        return _FakeQuery(self.db, name)

    def rpc(self, fn_name: str, params: dict[str, Any]) -> _FakeRpc:
        assert fn_name == "next_chain_code"
        org_id = str(params["p_org_id"])
        self._counters[org_id] = self._counters.get(org_id, 0) + 1
        return _FakeRpc(f"TR-{self._counters[org_id]:04d}")


def _make_jwt(user_id: str, email: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=30)
    return jwt.encode(
        {"sub": user_id, "email": email, "aud": "authenticated", "exp": int(exp.timestamp())},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def _override_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-anon",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )


def test_phase3_unauthorized_access_rejected() -> None:
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_supabase_admin] = lambda: _FakeSupabase()
    try:
        client = TestClient(app)
        assert client.get("/api/v1/counterparties").status_code == 401
        assert client.get("/api/v1/chains").status_code == 401
        assert client.get("/api/v1/dashboard/summary").status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_phase3_buyers_chains_isolation_and_pagination() -> None:
    fake_db = _FakeSupabase()
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db

    try:
        client = TestClient(app)
        uid_a = str(uuid.uuid4())
        uid_b = str(uuid.uuid4())
        tok_a = {"Authorization": f"Bearer {_make_jwt(uid_a, 'a@org.in')}"}
        tok_b = {"Authorization": f"Bearer {_make_jwt(uid_b, 'b@org.in')}"}

        # Bootstrap Org A and Org B
        org_a = client.post(
            "/api/v1/organizations/bootstrap",
            headers=tok_a,
            json={"organization_name": "Org A"},
        ).json()["organization"]["organization_id"]
        org_b = client.post(
            "/api/v1/organizations/bootstrap",
            headers=tok_b,
            json={"organization_name": "Org B"},
        ).json()["organization"]["organization_id"]
        assert org_a != org_b

        # Invalid GSTIN rejected
        bad_gst = client.post(
            "/api/v1/counterparties",
            headers=tok_a,
            json={"name": "Bad Buyer", "gstin": "INVALID123"},
        )
        assert bad_gst.status_code == 422

        # Create Buyer 1 & Buyer 2 in Org A
        b1 = client.post(
            "/api/v1/counterparties",
            headers=tok_a,
            json={
                "name": "Rohan Patel",
                "company_name": "Patel Industries",
                "email": "rohan@patel.in",
                "phone": "+91 9876543210",
                "gstin": "27AABCU9603R1ZM",
            },
        )
        assert b1.status_code == 201
        b1_id = b1.json()["id"]

        b2 = client.post(
            "/api/v1/counterparties",
            headers=tok_a,
            json={"name": "Meera Nair", "company_name": "Nair Exports"},
        )
        assert b2.status_code == 201
        b2_id = b2.json()["id"]

        # Update Buyer 2
        upd_b2 = client.patch(
            f"/api/v1/counterparties/{b2_id}",
            headers=tok_a,
            json={"company_name": "Nair Precision Exports"},
        )
        assert upd_b2.status_code == 200
        assert upd_b2.json()["company_name"] == "Nair Precision Exports"

        # Pagination for buyers
        page1 = client.get("/api/v1/counterparties?page=1&page_size=1", headers=tok_a)
        assert page1.status_code == 200
        assert page1.json()["total"] == 2
        assert len(page1.json()["items"]) == 1
        assert page1.json()["total_pages"] == 2

        # Cross-org buyer isolation: Org B cannot read Org A's buyer
        assert client.get(f"/api/v1/counterparties/{b1_id}", headers=tok_b).status_code == 404

        # Org B cannot create a chain referencing Org A's buyer
        cross_chain = client.post(
            "/api/v1/chains",
            headers=tok_b,
            json={
                "counterparty_id": b1_id,
                "title": "Hijacked Chain",
                "transaction_date": "2026-12-19",
            },
        )
        assert cross_chain.status_code == 400

        # Create two chains in Org A -> atomic unique TR-0001 and TR-0002
        c1 = client.post(
            "/api/v1/chains",
            headers=tok_a,
            json={
                "counterparty_id": b1_id,
                "title": "CNC Machined Shafts",
                "transaction_date": "2026-12-15",
                "expected_amount": 125000.50,
                "status": "active",
            },
        )
        assert c1.status_code == 201
        assert c1.json()["chain_code"] == "TR-0001"
        c1_id = c1.json()["id"]

        c2 = client.post(
            "/api/v1/chains",
            headers=tok_a,
            json={
                "counterparty_id": b1_id,
                "title": "Valve Assembly Lot 2",
                "transaction_date": "2026-12-19",
                "status": "disputed",
            },
        )
        assert c2.status_code == 201
        assert c2.json()["chain_code"] == "TR-0002"
        c2_id = c2.json()["id"]

        # Buyer 1 CANNOT be deleted while linked to chains
        del_b1 = client.delete(f"/api/v1/counterparties/{b1_id}", headers=tok_a)
        assert del_b1.status_code == 409

        # Buyer 2 CAN be deleted (no linked chains)
        del_b2 = client.delete(f"/api/v1/counterparties/{b2_id}", headers=tok_a)
        assert del_b2.status_code == 200
        assert del_b2.json()["deleted"] is True

        # Filtering & search for chains
        filtered = client.get("/api/v1/chains?status=disputed", headers=tok_a)
        assert filtered.status_code == 200
        assert filtered.json()["total"] == 1
        assert filtered.json()["items"][0]["id"] == c2_id

        searched = client.get("/api/v1/chains?search=TR-0001", headers=tok_a)
        assert searched.status_code == 200
        assert searched.json()["total"] == 1
        assert searched.json()["items"][0]["id"] == c1_id

        # Dashboard summary reflects real counts
        summary = client.get("/api/v1/dashboard/summary", headers=tok_a)
        assert summary.status_code == 200
        assert summary.json() == {
            "total_buyers": 1,
            "total_transactions": 2,
            "active_transactions": 1,
            "completed_transactions": 0,
            "attention_required_transactions": 1,
        }

        # Update & archive chain 2
        upd_c2 = client.patch(
            f"/api/v1/chains/{c2_id}",
            headers=tok_a,
            json={"status": "completed"},
        )
        assert upd_c2.status_code == 200
        assert upd_c2.json()["status"] == "completed"

        arch_c2 = client.delete(f"/api/v1/chains/{c2_id}", headers=tok_a)
        assert arch_c2.status_code == 200
        assert arch_c2.json()["status"] == "archived"

        # Cross-org chain read rejected
        assert client.get(f"/api/v1/chains/{c1_id}", headers=tok_b).status_code == 404

        # Org B summary is isolated (all zeros)
        summary_b = client.get("/api/v1/dashboard/summary", headers=tok_b)
        assert summary_b.status_code == 200
        assert summary_b.json()["total_buyers"] == 0
        assert summary_b.json()["total_transactions"] == 0
    finally:
        app.dependency_overrides.clear()
