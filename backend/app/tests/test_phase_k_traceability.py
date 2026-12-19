"""Phase K tests: Canonical Evidence Nodes, Relationships, Completeness, SHA-256 Integrity & Passport Snapshots."""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-k"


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
            "transaction_chains": [],
            "evidence_nodes": [],
            "evidence_relationships": [],
            "evidence_waivers": [],
            "evidence_passport_snapshots": [],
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


def test_phase_k_traceability_completeness_integrity_and_passports() -> None:
    db = _DB()
    org, other_org = str(uuid.uuid4()), str(uuid.uuid4())
    uid, other_uid = str(uuid.uuid4()), str(uuid.uuid4())
    chain_id = str(uuid.uuid4())

    db.db["organizations"] = [{"id": org, "name": "Apex"}, {"id": other_org, "name": "Other"}]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": org, "user_id": uid, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": other_org, "user_id": other_uid, "role": "owner"},
    ]
    db.db["transaction_chains"] = [{"id": chain_id, "organization_id": org, "chain_code": "TR-0001", "title": "Valve Supply"}]

    h = {"Authorization": f"Bearer {_token(uid, 'u@apex.in')}"}
    oh = {"Authorization": f"Bearer {_token(other_uid, 'o@other.in')}"}

    client = _client(db)
    try:
        # 1. Register commercial & order verified nodes + internal note + AI finding
        n1 = client.post(
            "/api/v1/traceability/nodes",
            headers=h,
            json={
                "chain_id": chain_id,
                "evidence_category": "commercial",
                "source_module": "procurement",
                "source_record_type": "rfq",
                "source_record_id": str(uuid.uuid4()),
                "title": "RFQ-0001",
                "verification_status": "verified",
                "event_timestamp": "2026-12-01T10:00:00Z",
            },
        ).json()
        n2 = client.post(
            "/api/v1/traceability/nodes",
            headers=h,
            json={
                "chain_id": chain_id,
                "evidence_category": "order",
                "source_module": "orders",
                "source_record_type": "purchase_order",
                "source_record_id": str(uuid.uuid4()),
                "title": "PO-0001",
                "verification_status": "verified",
                "event_timestamp": "2026-12-02T10:00:00Z",
            },
        ).json()
        # Internal note excluded from shared passport
        client.post(
            "/api/v1/traceability/nodes",
            headers=h,
            json={
                "chain_id": chain_id,
                "evidence_category": "approval",
                "source_module": "collaboration",
                "source_record_type": "note",
                "source_record_id": str(uuid.uuid4()),
                "title": "PRIVATE INTERNAL NOTE",
                "confidentiality": "internal",
                "verification_status": "verified",
            },
        )
        # AI node MUST NOT be marked verified
        ai_node = client.post(
            "/api/v1/traceability/nodes",
            headers=h,
            json={
                "chain_id": chain_id,
                "evidence_category": "quality",
                "source_module": "ai",
                "source_record_type": "finding",
                "source_record_id": str(uuid.uuid4()),
                "title": "AI Risk Observation",
                "is_ai_generated": True,
                "verification_status": "verified",
            },
        ).json()
        assert ai_node["verification_status"] == "pending"
        assert ai_node["provenance"] == "ai_generated"

        # 2. Cross-module link suggested -> reviewed to confirmed
        rel = client.post(
            "/api/v1/traceability/relationships",
            headers=h,
            json={
                "chain_id": chain_id,
                "source_node_id": n1["id"],
                "target_node_id": n2["id"],
                "relationship_type": "converted_to_po",
                "confidence": 0.95,
                "explanation": "PO references RFQ-0001",
            },
        ).json()
        assert rel["status"] == "suggested"
        assert (
            client.post(
                f"/api/v1/traceability/relationships/{rel['id']}/review",
                headers=h,
                json={"status": "confirmed"},
            ).json()["status"]
            == "confirmed"
        )
        # Cross-org isolation returns 404
        assert (
            client.post(
                f"/api/v1/traceability/relationships/{rel['id']}/review",
                headers=oh,
                json={"status": "rejected"},
            ).status_code
            == 404
        )

        # 3. Waiver excludes non-applicable category from completeness denominator
        client.post(
            f"/api/v1/traceability/chains/{chain_id}/waivers",
            headers=h,
            json={"category": "production", "reason": "Direct trading resale"},
        )
        comp = client.get(f"/api/v1/traceability/chains/{chain_id}/completeness", headers=h).json()
        assert comp["applicable_categories"] == 7
        assert comp["verified_categories"] == 3

        # 4. SHA-256 integrity verification (match & mismatch)
        raw = b"TRACEX AI TEST EVIDENCE"
        good_hash = hashlib.sha256(raw).hexdigest()
        b64 = base64.b64encode(raw).decode("ascii")
        assert client.post("/api/v1/traceability/integrity/verify", headers=h, json={"expected_sha256": good_hash, "actual_content_base64": b64}).json()["verified"] is True
        assert client.post("/api/v1/traceability/integrity/verify", headers=h, json={"expected_sha256": "0" * 64, "actual_content_base64": b64}).json()["verified"] is False

        # 5. Versioned Passport Snapshots v1 & v2 + internal exclusion + comparison
        p1 = client.post(f"/api/v1/traceability/chains/{chain_id}/passports", headers=h).json()
        assert p1["version_number"] == 1
        assert all("PRIVATE INTERNAL" not in n["title"] for n in p1["snapshot_payload"]["nodes"])

        # Add verified financial node & snapshot v2
        client.post(
            "/api/v1/traceability/nodes",
            headers=h,
            json={
                "chain_id": chain_id,
                "evidence_category": "financial",
                "source_module": "finance",
                "source_record_type": "invoice",
                "source_record_id": str(uuid.uuid4()),
                "title": "INV-0001 (₹50,000)",
                "verification_status": "verified",
            },
        )
        p2 = client.post(f"/api/v1/traceability/chains/{chain_id}/passports", headers=h).json()
        assert p2["version_number"] == 2
        cmp = client.get(f"/api/v1/traceability/passports/compare?a={p1['id']}&b={p2['id']}", headers=h).json()
        assert len(cmp["added"]) == 1
        assert cmp["added"][0]["title"] == "INV-0001 (₹50,000)"
        assert cmp["completeness_delta"] > 0
    finally:
        app.dependency_overrides.clear()
