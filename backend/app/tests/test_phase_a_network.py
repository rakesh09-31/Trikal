"""Phase A tests for Business Profiles, RBAC Team Management, and Industry Network Connections."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-a"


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
            self._db[self._table] = [r for r in rows if not all(r.get(k) == v for k, v in self._filters)]
            return _R([])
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
            "organization_invitations": [],
            "business_profiles": [],
            "business_connections": [],
            "organization_reports": [],
            "audit_logs": [],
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


def test_phase_a_profiles_rbac_discovery_and_connections() -> None:
    fake_db = _DB()
    app.dependency_overrides[get_settings] = _settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        uid_abc = str(uuid.uuid4())
        uid_xyz = str(uuid.uuid4())
        uid_viewer = str(uuid.uuid4())
        tok_abc = {"Authorization": f"Bearer {_jwt(uid_abc, 'owner@abc.in')}"}
        tok_xyz = {"Authorization": f"Bearer {_jwt(uid_xyz, 'owner@xyz.in')}"}
        tok_viewer = {"Authorization": f"Bearer {_jwt(uid_viewer, 'viewer@abc.in')}"}

        # Bootstrap ABC Manufacturing & XYZ Industries
        org_abc = client.post("/api/v1/organizations/bootstrap", headers=tok_abc, json={"organization_name": "ABC Manufacturing"}).json()["organization"]["organization_id"]
        org_xyz = client.post("/api/v1/organizations/bootstrap", headers=tok_xyz, json={"organization_name": "XYZ Industries"}).json()["organization"]["organization_id"]

        # Add a viewer member to ABC Manufacturing
        fake_db.db["organization_members"].append(
            {"id": str(uuid.uuid4()), "organization_id": org_abc, "user_id": uid_viewer, "role": "viewer"}
        )

        # Viewer cannot edit business profile or invite members
        assert client.put("/api/v1/organization/profile", headers=tok_viewer, json={"company_name": "Hack"}).status_code == 403
        assert client.post("/api/v1/organization/members/invite", headers=tok_viewer, json={"email": "x@y.com", "role": "employee"}).status_code == 403

        # Owner saves ABC Manufacturing profile (GSTIN supplied does NOT auto-verify)
        p_abc = client.put(
            "/api/v1/organization/profile",
            headers=tok_abc,
            json={
                "company_name": "ABC Manufacturing",
                "industry": "Manufacturing",
                "business_roles": ["manufacturer", "supplier", "msme"],
                "city": "Pune",
                "state": "Maharashtra",
                "gstin": "27AABCU9603R1ZM",
                "products_manufactured": ["CNC Shafts", "Precision Gears"],
                "is_discoverable": True,
            },
        )
        assert p_abc.status_code == 200
        assert p_abc.json()["verification_status"] == "unverified"

        # Owner invites procurement manager
        inv = client.post(
            "/api/v1/organization/members/invite",
            headers=tok_abc,
            json={"email": "buyer@abc.in", "role": "procurement_manager"},
        )
        assert inv.status_code == 201
        assert inv.json()["role"] == "procurement_manager"

        # Owner cannot remove self as the last owner
        owner_member_id = next(
            m["id"] for m in fake_db.db["organization_members"] if m["user_id"] == uid_abc
        )
        assert client.delete(f"/api/v1/organization/members/{owner_member_id}", headers=tok_abc).status_code == 400

        # XYZ Industries discovers ABC Manufacturing by industry & search
        found = client.get("/api/v1/network/businesses?industry=Manufacturing&search=CNC", headers=tok_xyz)
        assert found.status_code == 200
        assert len(found.json()) == 1
        assert found.json()[0]["organization_id"] == org_abc
        # Private GSTIN must NOT be exposed in public discovery card
        assert "gstin" not in found.json()[0]

        # XYZ sends connection request to ABC
        conn = client.post(
            "/api/v1/network/connections",
            headers=tok_xyz,
            json={"recipient_org_id": org_abc, "relationship_tag": "manufacturer", "note": "Looking for CNC shafts"},
        )
        assert conn.status_code == 201
        conn_id = conn.json()["id"]
        assert conn.json()["status"] == "pending"

        # ABC accepts connection
        accepted = client.patch(
            f"/api/v1/network/connections/{conn_id}",
            headers=tok_abc,
            json={"status": "accepted"},
        )
        assert accepted.status_code == 200
        assert accepted.json()["status"] == "accepted"

        # Self-connection rejected
        assert (
            client.post(
                "/api/v1/network/connections",
                headers=tok_abc,
                json={"recipient_org_id": org_abc, "relationship_tag": "partner"},
            ).status_code
            == 400
        )

        # Industries list returns taxonomy + live count
        inds = client.get("/api/v1/network/industries", headers=tok_xyz)
        assert inds.status_code == 200
        mfg = next(i for i in inds.json() if i["name"] == "Manufacturing")
        assert mfg["business_count"] == 1
    finally:
        app.dependency_overrides.clear()
