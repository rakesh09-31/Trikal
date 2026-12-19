"""Phase 4 tests for Document Upload, Validation, Storage Rollback, and Signed URLs."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase4-tests"

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
VALID_PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRfake-png-body"
VALID_CSV = b"item,qty,price\nBolt,10,5.00\n"


class _FakeResult:
    def __init__(self, data: Any) -> None:
        self.data = data


class _FakeBucket:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail_remove = False

    def upload(self, path: str, file: bytes, file_options: dict[str, Any] | None = None) -> dict[str, Any]:
        self.objects[path] = file
        return {"path": path}

    def create_signed_url(self, path: str, expires_in: int, options: dict[str, Any] | None = None) -> dict[str, Any]:
        suffix = "&download=1" if options and options.get("download") else ""
        return {"signedURL": f"https://storage.local/sign/{path}?exp={expires_in}{suffix}"}

    def remove(self, paths: list[str]) -> list[dict[str, Any]]:
        if self.fail_remove:
            raise RuntimeError("Simulated storage deletion failure")
        for p in paths:
            self.objects.pop(p, None)
        return [{"name": p} for p in paths]


class _FakeStorage:
    def __init__(self) -> None:
        self._buckets: dict[str, _FakeBucket] = {}

    def from_(self, name: str) -> _FakeBucket:
        return self._buckets.setdefault(name, _FakeBucket())


class _FakeQuery:
    def __init__(self, db: dict[str, list[dict[str, Any]]], table: str, fail_doc_insert: bool = False) -> None:
        self._db = db
        self._table = table
        self._fail_doc_insert = fail_doc_insert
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
            if self._table == "documents" and self._fail_doc_insert:
                raise RuntimeError("Simulated DB insert failure")
            rec = dict(self._payload)
            rec.setdefault("id", str(uuid.uuid4()))
            rec.setdefault("created_at", now)
            rec.setdefault("updated_at", now)
            rows.append(rec)
            return _FakeResult([rec])

        if self._op == "update" and self._payload is not None:
            updated = []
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
            "documents": [],
            "audit_logs": [],
        }
        self.storage = _FakeStorage()
        self.fail_doc_insert = False
        self._counters: dict[str, int] = {}

    def table(self, name: str) -> _FakeQuery:
        return _FakeQuery(self.db, name, fail_doc_insert=self.fail_doc_insert)

    def rpc(self, _fn: str, params: dict[str, Any]) -> _FakeRpc:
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
        MAX_UPLOAD_SIZE_MB=1,  # Small cap for fast size-limit test
    )


def test_phase4_unauthorized_upload_rejected() -> None:
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_supabase_admin] = lambda: _FakeSupabase()
    try:
        client = TestClient(app)
        res = client.post(
            "/api/v1/documents/upload",
            data={"chain_id": "abc", "category": "invoice"},
            files={"file": ("inv.pdf", VALID_PDF, "application/pdf")},
        )
        assert res.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_phase4_uploads_validation_isolation_and_rollbacks() -> None:
    fake_db = _FakeSupabase()
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db

    try:
        client = TestClient(app)
        tok_a = {"Authorization": f"Bearer {_make_jwt(str(uuid.uuid4()), 'a@org.in')}"}
        tok_b = {"Authorization": f"Bearer {_make_jwt(str(uuid.uuid4()), 'b@org.in')}"}

        client.post("/api/v1/organizations/bootstrap", headers=tok_a, json={"organization_name": "Org A"})
        client.post("/api/v1/organizations/bootstrap", headers=tok_b, json={"organization_name": "Org B"})

        buyer_a = client.post("/api/v1/counterparties", headers=tok_a, json={"name": "Buyer A"}).json()["id"]
        chain_a = client.post(
            "/api/v1/chains",
            headers=tok_a,
            json={"counterparty_id": buyer_a, "title": "Order 1", "transaction_date": "2026-12-19"},
        ).json()["id"]

        # Valid PDF, PNG, CSV uploads
        r_pdf = client.post(
            "/api/v1/documents/upload",
            headers=tok_a,
            data={"chain_id": chain_a, "category": "purchase_order"},
            files={"file": ("../../po_001.pdf", VALID_PDF, "application/pdf")},
        )
        assert r_pdf.status_code == 201
        pdf_id = r_pdf.json()["id"]
        assert r_pdf.json()["file_name"] == "po_001.pdf"

        r_png = client.post(
            "/api/v1/documents/upload",
            headers=tok_a,
            data={"chain_id": chain_a, "category": "delivery_challan"},
            files={"file": ("challan.png", VALID_PNG, "image/png")},
        )
        assert r_png.status_code == 201

        r_csv = client.post(
            "/api/v1/documents/upload",
            headers=tok_a,
            data={"chain_id": chain_a, "category": "purchase_order"},
            files={"file": ("po_lines.csv", VALID_CSV, "text/csv")},
        )
        assert r_csv.status_code == 201

        # Reject unsupported extension
        assert (
            client.post(
                "/api/v1/documents/upload",
                headers=tok_a,
                data={"chain_id": chain_a, "category": "other"},
                files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
            ).status_code
            == 400
        )

        # Reject invalid PDF magic bytes
        assert (
            client.post(
                "/api/v1/documents/upload",
                headers=tok_a,
                data={"chain_id": chain_a, "category": "invoice"},
                files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
            ).status_code
            == 400
        )

        # Reject empty file
        assert (
            client.post(
                "/api/v1/documents/upload",
                headers=tok_a,
                data={"chain_id": chain_a, "category": "invoice"},
                files={"file": ("empty.pdf", b"", "application/pdf")},
            ).status_code
            == 400
        )

        # Reject oversized file (> 1 MB test limit)
        assert (
            client.post(
                "/api/v1/documents/upload",
                headers=tok_a,
                data={"chain_id": chain_a, "category": "invoice"},
                files={"file": ("big.pdf", VALID_PDF + b"x" * (1024 * 1024 + 10), "application/pdf")},
            ).status_code
            == 413
        )

        # Cross-org upload rejection
        assert (
            client.post(
                "/api/v1/documents/upload",
                headers=tok_b,
                data={"chain_id": chain_a, "category": "invoice"},
                files={"file": ("inv.pdf", VALID_PDF, "application/pdf")},
            ).status_code
            == 400
        )

        # Coverage check: PO has 2 (multiple), DC has 1 (uploaded), INV missing
        listed = client.get(f"/api/v1/documents?chain_id={chain_a}", headers=tok_a)
        assert listed.status_code == 200
        cov = {c["category"]: c for c in listed.json()["coverage"]}
        assert cov["purchase_order"]["state"] == "multiple"
        assert cov["purchase_order"]["count"] == 2
        assert cov["delivery_challan"]["state"] == "uploaded"
        assert cov["invoice"]["state"] == "missing"

        # Preview signed URL & download signed URL
        meta = client.get(f"/api/v1/documents/{pdf_id}", headers=tok_a)
        assert meta.status_code == 200
        assert meta.json()["signed_url"].startswith("https://storage.local/sign/")

        dl = client.get(f"/api/v1/documents/{pdf_id}/download", headers=tok_a)
        assert dl.status_code == 200
        assert "download=1" in dl.json()["download_url"]

        # DB failure triggers Storage object rollback
        bucket = fake_db.storage.from_("tracex-documents")
        count_before = len(bucket.objects)
        fake_db.fail_doc_insert = True
        r_fail = client.post(
            "/api/v1/documents/upload",
            headers=tok_a,
            data={"chain_id": chain_a, "category": "invoice"},
            files={"file": ("rollback.pdf", VALID_PDF, "application/pdf")},
        )
        assert r_fail.status_code == 500
        assert len(bucket.objects) == count_before
        fake_db.fail_doc_insert = False

        # Storage delete failure preserves DB record
        bucket.fail_remove = True
        assert client.delete(f"/api/v1/documents/{pdf_id}", headers=tok_a).status_code == 502
        assert client.get(f"/api/v1/documents/{pdf_id}", headers=tok_a).status_code == 200
        bucket.fail_remove = False

        # Successful delete removes both Storage object and DB row
        assert client.delete(f"/api/v1/documents/{pdf_id}", headers=tok_a).status_code == 200
        assert client.get(f"/api/v1/documents/{pdf_id}", headers=tok_a).status_code == 404
    finally:
        app.dependency_overrides.clear()
