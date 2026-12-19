"""Phase C tests for Requirements, RFQs, Quotations, Revisions, Negotiations, Shortlist & Award."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-c"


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
            "business_requirements": [],
            "requirement_items": [],
            "rfqs": [],
            "rfq_items": [],
            "rfq_invitations": [],
            "quotations": [],
            "quotation_items": [],
            "quotation_versions": [],
            "quotation_negotiations": [],
            "quotation_awards": [],
            "rfq_activity_events": [],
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


def test_phase_c_full_rfq_quotation_negotiation_and_award_flow() -> None:
    fake_db = _DB()
    app.dependency_overrides[get_settings] = _settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        tok_buyer = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 'buyer@xyz.in')}"}
        tok_s1 = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 's1@abc.in')}"}
        tok_s2 = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 's2@prime.in')}"}
        tok_other = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 'x@other.in')}"}

        client.post("/api/v1/organizations/bootstrap", headers=tok_buyer, json={"organization_name": "XYZ Industries"})
        s1_org = client.post("/api/v1/organizations/bootstrap", headers=tok_s1, json={"organization_name": "ABC Manufacturing"}).json()["organization"]["organization_id"]
        s2_org = client.post("/api/v1/organizations/bootstrap", headers=tok_s2, json={"organization_name": "Prime Components"}).json()["organization"]["organization_id"]
        client.post("/api/v1/organizations/bootstrap", headers=tok_other, json={"organization_name": "Uninvited Corp"})

        # 1. Requirement create & publish
        req = client.post("/api/v1/requirements", headers=tok_buyer, json={"title": "CNC Shafts 100 units", "industry": "Manufacturing", "quantity": 100, "target_budget": 55000})
        assert req.status_code == 201
        req_id = req.json()["id"]
        assert client.post(f"/api/v1/requirements/{req_id}/publish", headers=tok_buyer).json()["status"] == "published"

        # 2. Private invited RFQ
        rfq = client.post("/api/v1/rfqs", headers=tok_buyer, json={"requirement_id": req_id, "title": "CNC Shafts RFQ", "visibility": "invited", "items": [{"description": "CNC Shaft", "quantity": 100}]})
        assert rfq.status_code == 201
        rfq_id = rfq.json()["id"]
        assert client.post(f"/api/v1/rfqs/{rfq_id}/publish", headers=tok_buyer).json()["status"] == "open"

        # Invite S1 and S2
        invs = client.post(f"/api/v1/rfqs/{rfq_id}/invite", headers=tok_buyer, json={"supplier_org_ids": [s1_org, s2_org]})
        assert invs.status_code == 200
        assert len(invs.json()) == 2

        # Uninvited org CANNOT view private RFQ
        assert client.get(f"/api/v1/rfqs/{rfq_id}", headers=tok_other).status_code == 404

        # S1 views private RFQ -> real 'viewed' event recorded
        assert client.get(f"/api/v1/rfqs/{rfq_id}", headers=tok_s1).status_code == 200
        inv_list = client.get(f"/api/v1/rfqs/{rfq_id}/invitations", headers=tok_buyer).json()
        s1_inv = next(i for i in inv_list if i["supplier_org_id"] == s1_org)
        assert s1_inv["status"] == "viewed"
        assert s1_inv["viewed_at"] is not None

        # 3. S1 & S2 submit quotations
        q1 = client.post(
            f"/api/v1/rfqs/{rfq_id}/quotations",
            headers=tok_s1,
            json={"reference_number": "Q-ABC-1", "submit_immediately": True, "lead_time_days": 10, "items": [{"description": "CNC Shaft", "quantity": 100, "unit_price": 500, "tax_rate": 0}]},
        )
        assert q1.status_code == 201
        q1_id = q1.json()["id"]

        # Duplicate quotation rejected
        assert client.post(
            f"/api/v1/rfqs/{rfq_id}/quotations",
            headers=tok_s1,
            json={"reference_number": "Q-ABC-DUP", "items": [{"description": "CNC Shaft", "quantity": 100, "unit_price": 490}]},
        ).status_code == 409

        q2 = client.post(
            f"/api/v1/rfqs/{rfq_id}/quotations",
            headers=tok_s2,
            json={"reference_number": "Q-PRIME-1", "submit_immediately": True, "lead_time_days": 15, "items": [{"description": "CNC Shaft", "quantity": 100, "unit_price": 520, "tax_rate": 0}]},
        )
        assert q2.status_code == 201
        q2_id = q2.json()["id"]

        # Confidentiality: S2 CANNOT read S1's quotation
        assert client.get(f"/api/v1/quotations/{q1_id}", headers=tok_s2).status_code == 404

        # 4. Buyer compares quotations
        cmp = client.get(f"/api/v1/rfqs/{rfq_id}/comparison", headers=tok_buyer)
        assert cmp.status_code == 200
        assert cmp.json()["quotation_count"] == 2
        assert cmp.json()["summary"]["lowest_total"] == 50000.0

        # 5. Negotiation + revision history preserved
        neg = client.post(
            f"/api/v1/quotations/{q1_id}/negotiations",
            headers=tok_buyer,
            json={"proposed_price": 48000, "message": "Can you offer 4% volume discount?"},
        )
        assert neg.status_code == 201
        neg_id = neg.json()["id"]

        resp = client.post(
            f"/api/v1/negotiations/{neg_id}/respond",
            headers=tok_s1,
            json={"status": "revised", "supplier_response": "Revised to 485 per unit."},
        )
        assert resp.status_code == 200

        rev = client.post(
            f"/api/v1/quotations/{q1_id}/revise",
            headers=tok_s1,
            json={"items": [{"description": "CNC Shaft", "quantity": 100, "unit_price": 485, "tax_rate": 0}]},
        )
        assert rev.status_code == 200
        assert rev.json()["version_number"] == 2
        assert len(rev.json()["versions"]) == 2

        # 6. Shortlist & Award
        assert client.post(f"/api/v1/quotations/{q1_id}/shortlist", headers=tok_buyer).json()["is_shortlisted"] is True
        award = client.post(f"/api/v1/rfqs/{rfq_id}/award", headers=tok_buyer, json={"quotation_id": q1_id, "award_note": "Best lead time and revised price"})
        assert award.status_code == 201

        # Double award rejected
        assert client.post(f"/api/v1/rfqs/{rfq_id}/award", headers=tok_buyer, json={"quotation_id": q2_id}).status_code == 409

        # Accepted quotation is LOCKED against revision
        assert client.post(
            f"/api/v1/quotations/{q1_id}/revise",
            headers=tok_s1,
            json={"items": [{"description": "CNC Shaft", "quantity": 100, "unit_price": 999}]},
        ).status_code == 400
    finally:
        app.dependency_overrides.clear()
