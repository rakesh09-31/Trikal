"""Phase 6 tests for Evidence Graph matching, Mandatory Demo Scenario, and Reconciliation APIs."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app
from app.services.matcher import suggest_evidence_links
from app.services.reconciler import run_deterministic_reconciliation

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase6-tests"


def test_mandatory_demonstration_scenario() -> None:
    """PO=100, DC=100, AR=90, INV=100 (50,000 INR), PAY=30,000 INR."""
    docs = [
        {
            "id": "po-1",
            "doc_type": "purchase_order",
            "file_name": "po.pdf",
            "document_number": "PO-100",
            "extracted_json": {
                "fields": {
                    "po_number": "PO-100",
                    "buyer_name": "Acme Corp",
                    "po_date": "2026-12-01",
                    "ordered_quantity": 100,
                    "total_amount": 50000,
                }
            },
        },
        {
            "id": "dc-1",
            "doc_type": "delivery_challan",
            "file_name": "dc.pdf",
            "document_number": "DC-100",
            "extracted_json": {
                "fields": {
                    "dc_number": "DC-100",
                    "related_po_number": "PO-100",
                    "buyer_name": "Acme Corp",
                    "delivery_date": "2026-12-05",
                    "delivered_quantity": 100,
                }
            },
        },
        {
            "id": "ar-1",
            "doc_type": "acceptance_record",
            "file_name": "ar.pdf",
            "document_number": "AR-100",
            "extracted_json": {
                "fields": {
                    "acceptance_reference": "AR-100",
                    "related_po_number": "PO-100",
                    "related_dc_number": "DC-100",
                    "buyer_name": "Acme Corp",
                    "acceptance_date": "2026-12-06",
                    "accepted_quantity": 90,
                }
            },
        },
        {
            "id": "inv-1",
            "doc_type": "invoice",
            "file_name": "inv.pdf",
            "document_number": "INV-100",
            "extracted_json": {
                "fields": {
                    "invoice_number": "INV-100",
                    "related_po_number": "PO-100",
                    "buyer_name": "Acme Corp",
                    "invoice_date": "2026-12-07",
                    "invoiced_quantity": 100,
                    "total_amount": 50000,
                }
            },
        },
        {
            "id": "pay-1",
            "doc_type": "payment_record",
            "file_name": "pay.pdf",
            "document_number": "PAY-100",
            "extracted_json": {
                "fields": {
                    "payment_reference": "UTR-999",
                    "related_invoice_number": "INV-100",
                    "buyer_name": "Acme Corp",
                    "payment_date": "2026-12-15",
                    "amount_paid": 30000,
                }
            },
        },
    ]

    # Auto-matcher should produce high-confidence explainable links
    suggestions = suggest_evidence_links(docs)
    po_dc = next(s for s in suggestions if s.source_document_id == "po-1" and s.target_document_id == "dc-1")
    assert po_dc.confidence >= 0.85
    assert "PO reference matches exactly." in po_dc.reasons

    inv_pay = next(s for s in suggestions if s.source_document_id == "inv-1" and s.target_document_id == "pay-1")
    assert inv_pay.confidence >= 0.85
    assert "Invoice reference matches exactly." in inv_pay.reasons

    confirmed_links = [
        {"source_document_id": "po-1", "target_document_id": "dc-1"},
        {"source_document_id": "dc-1", "target_document_id": "ar-1"},
        {"source_document_id": "ar-1", "target_document_id": "inv-1"},
        {"source_document_id": "inv-1", "target_document_id": "pay-1"},
    ]

    result = run_deterministic_reconciliation(docs, {}, confirmed_links)
    by_key = {c.key: c for c in result.comparisons}

    # 1. PO vs DC: 100 ordered, 100 delivered — matched
    assert by_key["po_vs_dc"].status == "matched"
    assert by_key["po_vs_dc"].difference == "0 units"

    # 2. DC vs AR: 100 delivered, 90 accepted — 10-unit discrepancy
    assert by_key["dc_vs_ar"].status == "discrepancy"
    assert by_key["dc_vs_ar"].difference == "10 units"

    # 3. AR vs Invoice: 90 accepted, 100 invoiced — 10 units beyond accepted
    assert by_key["ar_vs_inv"].status == "discrepancy"
    assert by_key["ar_vs_inv"].difference == "10 units"

    # 4. Invoice vs Payment: 50,000 invoice, 30,000 received — 20,000 outstanding (no auto-deduction)
    assert by_key["inv_vs_pay"].status == "discrepancy"
    assert result.financial_summary["invoice_total"] == 50000.0
    assert result.financial_summary["verified_payments"] == 30000.0
    assert result.financial_summary["outstanding_balance"] == 20000.0
    assert result.overall_status == "disputed"


def test_overpayment_and_missing_payment_semantics() -> None:
    docs_over = [
        {"id": "i1", "doc_type": "invoice", "file_name": "i.pdf", "extracted_json": {"fields": {"total_amount": 1000}}},
        {"id": "p1", "doc_type": "payment_record", "file_name": "p.pdf", "extracted_json": {"fields": {"amount_paid": 1200}}},
    ]
    out_over = run_deterministic_reconciliation(docs_over, {}, [])
    assert any(d.rule_code == "PAYMENT_OVERPAYMENT" for d in out_over.discrepancies)
    assert out_over.financial_summary["outstanding_balance"] == -200.0

    docs_no_pay = [
        {"id": "i1", "doc_type": "invoice", "file_name": "i.pdf", "extracted_json": {"fields": {"total_amount": 1000}}},
    ]
    out_no_pay = run_deterministic_reconciliation(docs_no_pay, {}, [])
    missing_pay = next(d for d in out_no_pay.discrepancies if d.rule_code == "MISSING_PAYMENT_RECORD")
    assert missing_pay.severity == "informational"
    assert "does not prove no payment was made" in missing_pay.message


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
            "document_line_items": [],
            "evidence_links": [],
            "reconciliation_results": [],
            "reconciliation_discrepancies": [],
            "audit_logs": [],
        }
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


def test_phase6_api_links_reconcile_audit_and_org_isolation() -> None:
    fake_db = _FakeSupabase()
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        uid_a = str(uuid.uuid4())
        tok_a = {"Authorization": f"Bearer {_make_jwt(uid_a, 'a@org.in')}"}
        tok_b = {"Authorization": f"Bearer {_make_jwt(str(uuid.uuid4()), 'b@org.in')}"}

        org_a = client.post("/api/v1/organizations/bootstrap", headers=tok_a, json={"organization_name": "Org A"}).json()["organization"]["organization_id"]
        client.post("/api/v1/organizations/bootstrap", headers=tok_b, json={"organization_name": "Org B"})

        buyer_a = client.post("/api/v1/counterparties", headers=tok_a, json={"name": "Buyer A"}).json()["id"]
        chain_a = client.post(
            "/api/v1/chains",
            headers=tok_a,
            json={"counterparty_id": buyer_a, "title": "Demo Chain", "transaction_date": "2026-12-19"},
        ).json()["id"]

        # Seed two documents directly in fake_db under Org A
        po_id = str(uuid.uuid4())
        dc_id = str(uuid.uuid4())
        fake_db.db["documents"].extend(
            [
                {
                    "id": po_id,
                    "organization_id": org_a,
                    "chain_id": chain_a,
                    "doc_type": "purchase_order",
                    "file_name": "po.pdf",
                    "document_number": "PO-1",
                    "extracted_json": {"fields": {"po_number": "PO-1", "ordered_quantity": 100}},
                },
                {
                    "id": dc_id,
                    "organization_id": org_a,
                    "chain_id": chain_a,
                    "doc_type": "delivery_challan",
                    "file_name": "dc.pdf",
                    "document_number": "DC-1",
                    "extracted_json": {"fields": {"related_po_number": "PO-1", "delivered_quantity": 100}},
                },
            ]
        )

        # Auto-match suggests a link
        matched = client.post(f"/api/v1/chains/{chain_a}/match-documents", headers=tok_a)
        assert matched.status_code == 200
        assert len(matched.json()) == 1
        link_id = matched.json()[0]["id"]
        assert matched.json()[0]["status"] == "suggested"

        # Confirm the suggested link
        confirmed = client.patch(
            f"/api/v1/evidence-links/{link_id}",
            headers=tok_a,
            json={"status": "confirmed", "explanation": "Verified PO ref"},
        )
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "confirmed"

        # Run reconciliation
        rec = client.post(f"/api/v1/chains/{chain_a}/reconcile", headers=tok_a)
        assert rec.status_code == 200
        assert len(rec.json()["discrepancies"]) >= 1
        disc_id = rec.json()["discrepancies"][0]["id"]

        # Review & resolve discrepancy with audit trail
        upd_disc = client.patch(
            f"/api/v1/discrepancies/{disc_id}",
            headers=tok_a,
            json={"review_status": "resolved", "note": "Follow-up pending buyer docs"},
        )
        assert upd_disc.status_code == 200
        assert upd_disc.json()["resolved"] is True

        # Cross-org isolation
        assert client.get(f"/api/v1/chains/{chain_a}/evidence-graph", headers=tok_b).status_code == 404
        assert client.post(f"/api/v1/chains/{chain_a}/reconcile", headers=tok_b).status_code == 404
        assert client.patch(f"/api/v1/evidence-links/{link_id}", headers=tok_b, json={"status": "rejected"}).status_code == 404
        assert client.patch(f"/api/v1/discrepancies/{disc_id}", headers=tok_b, json={"review_status": "open", "note": "nope"}).status_code == 404

        # Audit logs recorded
        actions = {a["action"] for a in fake_db.db["audit_logs"]}
        assert "evidence_links.auto_matched" in actions
        assert "evidence_link.reviewed" in actions
        assert "chain.reconciled" in actions
        assert "discrepancy.reviewed" in actions
    finally:
        app.dependency_overrides.clear()
