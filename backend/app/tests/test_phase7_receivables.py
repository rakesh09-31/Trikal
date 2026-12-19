"""Phase 7 tests for Receivables Intelligence & Transaction Evidence Passport PDFs."""

from datetime import date, datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app
from app.services.receivables import aggregate_receivables_summary, compute_invoice_receivable

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase7-tests"


def test_mandatory_partial_payment_and_edge_cases() -> None:
    today = date(2026, 12, 19)
    inv_doc = {
        "id": "inv-1",
        "chain_id": "chain-1",
        "doc_type": "invoice",
        "document_number": "INV-001",
        "extracted_json": {
            "fields": {
                "invoice_number": "INV-001",
                "invoice_date": "2026-12-01",
                "due_date": "2026-12-31",
                "total_amount": 50000,
                "currency": "INR",
            }
        },
    }
    payments = [
        {"id": "p1", "doc_type": "payment_record", "verification_status": "verified", "extracted_json": {"fields": {"payment_reference": "UTR-1", "related_invoice_number": "INV-001", "payment_date": "2026-12-05", "amount_paid": 10000}}},
        {"id": "p2", "doc_type": "payment_record", "verification_status": "verified", "extracted_json": {"fields": {"payment_reference": "UTR-2", "related_invoice_number": "INV-001", "payment_date": "2026-12-10", "amount_paid": 15000}}},
        {"id": "p3", "doc_type": "payment_record", "verification_status": "verified", "extracted_json": {"fields": {"payment_reference": "UTR-3", "related_invoice_number": "INV-001", "payment_date": "2026-12-12", "amount_paid": 5000}}},
        # Duplicate reference MUST be excluded
        {"id": "p4", "doc_type": "payment_record", "verification_status": "verified", "extracted_json": {"fields": {"payment_reference": "UTR-3", "related_invoice_number": "INV-001", "payment_date": "2026-12-12", "amount_paid": 5000}}},
        # Unverified payment MUST be excluded
        {"id": "p5", "doc_type": "payment_record", "verification_status": "pending", "extracted_json": {"fields": {"payment_reference": "UTR-PENDING", "related_invoice_number": "INV-001", "payment_date": "2026-12-15", "amount_paid": 20000}}},
    ]

    res = compute_invoice_receivable(inv_doc, payments, as_of_date=today)
    assert res.invoice_amount == 50000.0
    assert res.verified_payments_received == 30000.0
    assert res.outstanding_amount == 20000.0
    assert res.payment_status == "partially_paid"
    assert res.is_overdue is False
    assert res.payment_count == 3
    assert res.duplicate_payment_count == 1
    assert res.unverified_payment_count == 1
    assert res.last_payment_date == "2026-12-12"
    assert "₹20,000.00" in res.explanation


def test_due_date_unknown_overdue_full_and_overpayment_statuses() -> None:
    today = date(2026, 12, 19)

    # Missing due date -> MUST NOT be labeled overdue
    no_due = compute_invoice_receivable(
        {"id": "i1", "doc_type": "invoice", "extracted_json": {"fields": {"total_amount": 1000}}},
        [],
        as_of_date=today,
    )
    assert no_due.payment_status == "due_date_unknown"
    assert no_due.is_overdue is False

    # Past due date & unpaid -> overdue
    overdue = compute_invoice_receivable(
        {"id": "i2", "doc_type": "invoice", "extracted_json": {"fields": {"total_amount": 1000, "due_date": "2026-12-09"}}},
        [],
        as_of_date=today,
    )
    assert overdue.payment_status == "overdue"
    assert overdue.is_overdue is True
    assert overdue.days_overdue == 10

    # Future due date & unpaid -> unpaid
    unpaid = compute_invoice_receivable(
        {"id": "i3", "doc_type": "invoice", "extracted_json": {"fields": {"total_amount": 1000, "due_date": "2026-12-29"}}},
        [],
        as_of_date=today,
    )
    assert unpaid.payment_status == "unpaid"

    # Full payment -> paid
    paid = compute_invoice_receivable(
        {"id": "i4", "doc_type": "invoice", "extracted_json": {"fields": {"total_amount": 1000}}},
        [{"id": "p", "doc_type": "payment_record", "verification_status": "verified", "extracted_json": {"fields": {"amount_paid": 1000}}}],
        as_of_date=today,
    )
    assert paid.payment_status == "paid"

    # Overpayment -> overpaid
    overpaid = compute_invoice_receivable(
        {"id": "i5", "doc_type": "invoice", "extracted_json": {"fields": {"total_amount": 1000}}},
        [{"id": "p", "doc_type": "payment_record", "verification_status": "verified", "extracted_json": {"fields": {"amount_paid": 1250}}}],
        as_of_date=today,
    )
    assert overpaid.payment_status == "overpaid"
    assert overpaid.outstanding_amount == -250.0

    summary = aggregate_receivables_summary([no_due, overdue, unpaid, paid, overpaid])
    assert summary.total_invoices == 5
    assert summary.overdue_invoices == 1
    assert summary.overdue_receivables == 1000.0
    assert summary.due_date_unknown_invoices == 1
    assert summary.paid_invoices == 1
    assert summary.overpaid_invoices == 1


class _FakeResult:
    def __init__(self, data: Any) -> None:
        self.data = data


class _FakeBucket:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def upload(self, path: str, file: bytes, file_options: dict[str, Any] | None = None) -> dict[str, Any]:
        self.objects[path] = file
        return {"path": path}

    def create_signed_url(self, path: str, expires_in: int, options: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"signedURL": f"https://storage.local/sign/{path}?exp={expires_in}&download=1"}


class _FakeStorage:
    def __init__(self) -> None:
        self._buckets: dict[str, _FakeBucket] = {}

    def from_(self, name: str) -> _FakeBucket:
        return self._buckets.setdefault(name, _FakeBucket())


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
            "document_line_items": [],
            "evidence_links": [],
            "reconciliation_results": [],
            "reconciliation_discrepancies": [],
            "pdf_exports": [],
            "audit_logs": [],
        }
        self.storage = _FakeStorage()
        self._counters: dict[str, int] = {}

    def table(self, name: str) -> _FakeQuery:
        return _FakeQuery(self.db, name)

    def rpc(self, _fn: str, params: dict[str, Any]) -> _FakeRpc:
        org_id = str(params["p_org_id"])
        self._counters[org_id] = self._counters.get(org_id, 0) + 1
        return _FakeRpc(f"TR-{self._counters[org_id]:04d}")


def _make_jwt(uid: str, email: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=30)
    return jwt.encode(
        {"sub": uid, "email": email, "aud": "authenticated", "exp": int(exp.timestamp())},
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


def test_evidence_passport_pdf_generation_download_and_isolation() -> None:
    fake_db = _FakeSupabase()
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        tok_a = {"Authorization": f"Bearer {_make_jwt(str(uuid.uuid4()), 'a@org.in')}"}
        tok_b = {"Authorization": f"Bearer {_make_jwt(str(uuid.uuid4()), 'b@org.in')}"}

        org_a = client.post("/api/v1/organizations/bootstrap", headers=tok_a, json={"organization_name": "Org A"}).json()["organization"]["organization_id"]
        client.post("/api/v1/organizations/bootstrap", headers=tok_b, json={"organization_name": "Org B"})

        buyer_a = client.post("/api/v1/counterparties", headers=tok_a, json={"name": "Acme Buyer"}).json()["id"]
        chain_a = client.post(
            "/api/v1/chains",
            headers=tok_a,
            json={"counterparty_id": buyer_a, "title": "Passport Demo", "transaction_date": "2026-12-19"},
        ).json()["id"]

        # Seed invoice + verified payment
        inv_id = str(uuid.uuid4())
        pay_id = str(uuid.uuid4())
        fake_db.db["documents"].extend(
            [
                {
                    "id": inv_id,
                    "organization_id": org_a,
                    "chain_id": chain_a,
                    "doc_type": "invoice",
                    "file_name": "inv.pdf",
                    "document_number": "INV-001",
                    "verification_status": "verified",
                    "extracted_json": {"fields": {"invoice_number": "INV-001", "total_amount": 50000}},
                },
                {
                    "id": pay_id,
                    "organization_id": org_a,
                    "chain_id": chain_a,
                    "doc_type": "payment_record",
                    "file_name": "pay.pdf",
                    "document_number": "UTR-1",
                    "verification_status": "verified",
                    "extracted_json": {"fields": {"payment_reference": "UTR-1", "related_invoice_number": "INV-001", "amount_paid": 30000}},
                },
            ]
        )

        # Receivables API checks
        rec_sum = client.get("/api/v1/receivables/summary", headers=tok_a)
        assert rec_sum.status_code == 200
        assert rec_sum.json()["total_invoiced_amount"] == 50000.0
        assert rec_sum.json()["total_verified_payments"] == 30000.0
        assert rec_sum.json()["total_outstanding_receivables"] == 20000.0

        # Generate Evidence Passport PDF
        gen = client.post(f"/api/v1/chains/{chain_a}/evidence-passport", headers=tok_a)
        assert gen.status_code == 201
        report_id = gen.json()["id"]
        assert gen.json()["file_size_bytes"] > 500
        assert "download=1" in gen.json()["download_url"]

        # Verify actual stored bytes are a valid PDF
        stored_objs = fake_db.storage.from_("tracex-documents").objects
        assert len(stored_objs) == 1
        pdf_bytes = next(iter(stored_objs.values()))
        assert pdf_bytes.startswith(b"%PDF-")

        # List & download authorization
        listed = client.get(f"/api/v1/evidence-passports?chain_id={chain_a}", headers=tok_a)
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        # Org B cannot read receivables, list passports, or download Org A's report
        assert client.get(f"/api/v1/receivables/invoices/{inv_id}", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/chains/{chain_a}/receivables", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/evidence-passports/{report_id}/download", headers=tok_b).status_code == 404
    finally:
        app.dependency_overrides.clear()
