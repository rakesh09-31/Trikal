"""Phase 2 tests for JWT verification, organization bootstrap, and two-org isolation."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi import Depends
from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import OrganizationMembership, get_supabase_admin, require_org_membership
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-unit-tests-only"


class _FakeQueryResult:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _InMemoryTableQuery:
    def __init__(self, db: dict[str, list[dict[str, Any]]], table_name: str) -> None:
        self._db = db
        self._table = table_name
        self._op: str | None = None
        self._filters: list[tuple[str, Any]] = []
        self._payload: dict[str, Any] | None = None

    def select(self, *_args: Any) -> "_InMemoryTableQuery":
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> "_InMemoryTableQuery":
        self._op = "insert"
        self._payload = payload
        return self

    def delete(self) -> "_InMemoryTableQuery":
        self._op = "delete"
        return self

    def eq(self, col: str, value: Any) -> "_InMemoryTableQuery":
        self._filters.append((col, value))
        return self

    def execute(self) -> _FakeQueryResult:
        rows = self._db.setdefault(self._table, [])
        if self._op == "insert" and self._payload is not None:
            record = dict(self._payload)
            record.setdefault("id", str(uuid.uuid4()))
            rows.append(record)
            return _FakeQueryResult([record])

        if self._op == "delete":
            remaining = [
                r for r in rows if not all(r.get(k) == v for k, v in self._filters)
            ]
            self._db[self._table] = remaining
            return _FakeQueryResult([])

        matched = [r for r in rows if all(r.get(k) == v for k, v in self._filters)]
        if self._table == "organization_members":
            enriched: list[dict[str, Any]] = []
            orgs_by_id = {o["id"]: o for o in self._db.get("organizations", [])}
            for m in matched:
                copy_m = dict(m)
                copy_m["organizations"] = orgs_by_id.get(m["organization_id"])
                enriched.append(copy_m)
            return _FakeQueryResult(enriched)

        return _FakeQueryResult(matched)


class _InMemoryAuthAdmin:
    def update_user_by_id(self, _uid: str, _attrs: dict[str, Any]) -> None:
        return None


class _InMemoryAuth:
    def __init__(self) -> None:
        self.admin = _InMemoryAuthAdmin()


class InMemorySupabaseClient:
    """Minimal in-memory Supabase client double for deterministic backend unit tests."""

    def __init__(self) -> None:
        self.db: dict[str, list[dict[str, Any]]] = {
            "organizations": [],
            "organization_members": [],
            "audit_logs": [],
        }
        self.auth = _InMemoryAuth()

    def table(self, name: str) -> _InMemoryTableQuery:
        return _InMemoryTableQuery(self.db, name)


def _make_jwt(
    user_id: str,
    email: str,
    full_name: str = "Test User",
    expired: bool = False,
    secret: str = TEST_JWT_SECRET,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    payload = {
        "sub": user_id,
        "email": email,
        "aud": "authenticated",
        "exp": int(exp.timestamp()),
        "user_metadata": {"full_name": full_name},
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def _override_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-anon",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )


def test_unauthenticated_requests_are_rejected() -> None:
    app.dependency_overrides[get_settings] = _override_settings
    fake_db = InMemorySupabaseClient()
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        assert client.get("/api/v1/me").status_code == 401
        assert (
            client.post(
                "/api/v1/organizations/bootstrap",
                json={"organization_name": "Acme Supplies"},
            ).status_code
            == 401
        )
    finally:
        app.dependency_overrides.clear()


def test_invalid_and_expired_tokens_are_rejected() -> None:
    app.dependency_overrides[get_settings] = _override_settings
    fake_db = InMemorySupabaseClient()
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        expired_token = _make_jwt("user-1", "u1@example.com", expired=True)
        bad_sig_token = _make_jwt("user-1", "u1@example.com", secret="wrong-secret-key-1234567890123456")

        assert (
            client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code
            == 401
        )
        assert (
            client.get("/api/v1/me", headers={"Authorization": f"Bearer {bad_sig_token}"}).status_code
            == 401
        )
    finally:
        app.dependency_overrides.clear()


def test_bootstrap_idempotency_and_two_org_isolation() -> None:
    app.dependency_overrides[get_settings] = _override_settings
    fake_db = InMemorySupabaseClient()
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db

    # Temporary route using require_org_membership to test dependency-level org guard
    @app.get("/api/v1/_test-org-guard")
    def _guarded_route(
        membership: OrganizationMembership = Depends(require_org_membership),
    ) -> dict[str, str]:
        return {"organization_id": membership.organization_id}

    try:
        client = TestClient(app)

        user_a_id = str(uuid.uuid4())
        user_b_id = str(uuid.uuid4())
        token_a = _make_jwt(user_a_id, "alice@supplier-a.in", "Alice")
        token_b = _make_jwt(user_b_id, "bob@supplier-b.in", "Bob")

        # 1. Bootstrap Org A for User A
        res_a1 = client.post(
            "/api/v1/organizations/bootstrap",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"organization_name": "Supplier A Pvt Ltd", "gstin": "27AAAAA0000A1Z5"},
        )
        assert res_a1.status_code == 200
        body_a1 = res_a1.json()
        assert body_a1["created"] is True
        assert body_a1["organization"]["role"] == "owner"
        org_a_id = body_a1["organization"]["organization_id"]

        # 2. Duplicate bootstrap for User A is idempotent (no duplicate org created)
        res_a2 = client.post(
            "/api/v1/organizations/bootstrap",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"organization_name": "Different Name Should Be Ignored"},
        )
        assert res_a2.status_code == 200
        assert res_a2.json()["created"] is False
        assert res_a2.json()["organization"]["organization_id"] == org_a_id
        assert len(fake_db.db["organizations"]) == 1

        # 3. Bootstrap Org B for User B
        res_b = client.post(
            "/api/v1/organizations/bootstrap",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"organization_name": "Supplier B LLP"},
        )
        assert res_b.status_code == 200
        org_b_id = res_b.json()["organization"]["organization_id"]
        assert org_b_id != org_a_id

        # 4. /api/v1/me returns User A's own organization
        me_a = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token_a}"})
        assert me_a.status_code == 200
        assert me_a.json()["user"]["id"] == user_a_id
        assert me_a.json()["active_organization"]["organization_id"] == org_a_id

        # 5. Cross-organization access is rejected (User A requesting Org B)
        cross_me = client.get(
            "/api/v1/me",
            headers={
                "Authorization": f"Bearer {token_a}",
                "X-Organization-Id": org_b_id,
            },
        )
        assert cross_me.status_code == 403

        cross_guard = client.get(
            "/api/v1/_test-org-guard",
            headers={
                "Authorization": f"Bearer {token_a}",
                "X-Organization-Id": org_b_id,
            },
        )
        assert cross_guard.status_code == 403

        # 6. Own-organization access succeeds
        own_guard = client.get(
            "/api/v1/_test-org-guard",
            headers={
                "Authorization": f"Bearer {token_a}",
                "X-Organization-Id": org_a_id,
            },
        )
        assert own_guard.status_code == 200
        assert own_guard.json()["organization_id"] == org_a_id
    finally:
        app.dependency_overrides.clear()
        app.router.routes = [
            r for r in app.router.routes if getattr(r, "path", None) != "/api/v1/_test-org-guard"
        ]
