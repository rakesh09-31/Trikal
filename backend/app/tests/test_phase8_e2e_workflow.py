"""Phase 8 End-to-End Integration Test: Complete Mandatory Demo Scenario & Org Isolation."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app
from app.schemas.extraction import GeminiExtractionOutput
from app.services.extraction_service import ExtractionService

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase8-e2e"


def _make_pdf(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").replace("\n", ") Tj T* (")
    stream = f"BT /F1 12 Tf 50 750 Td 14 TL ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offs = [0]
    for o in objs:
        offs.append(len(out))
        out.extend(o)
    xref = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offs[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


class _R:
    def __init__(self, data: Any) -> None:
        self.data = data


class _B:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def upload(self, path: str, file: bytes, file_options: dict[str, Any] | None = None) -> dict[str, Any]:
        self.objects[path] = file
        return {"path": path}

    def download(self, path: str) -> bytes:
        return self.objects[path]

    def create_signed_url(self, path: str, expires_in: int, options: dict[str, Any] | None = None) -> dict[str, Any]:
        dl = "&download=1" if options and options.get("download") else ""
        return {"signedURL": f"https://storage.local/sign/{path}?exp={expires_in}{dl}"}

    def remove(self, paths: list[str]) -> list[dict[str, Any]]:
        for p in paths:
            self.objects.pop(p, None)
        return []


class _S:
    def __init__(self) -> None:
        self._b: dict[str, _B] = {}

    def from_(self, name: str) -> _B:
        return self._b.setdefault(name, _B())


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


class _Rpc:
    def __init__(self, v: Any) -> None:
        self._v = v

    def execute(self) -> _R:
        return _R(self._v)


class _DB:
    def __init__(self) -> None:
        self.db: dict[str, list[dict[str, Any]]] = {
            "organizations": [],
            "organization_members": [],
            "counterparties": [],
            "transaction_chains": [],
            "documents": [],
            "document_line_items": [],
            "extraction_jobs": [],
            "extracted_fields": [],
            "evidence_links": [],
            "reconciliation_results": [],
            "reconciliation_discrepancies": [],
            "pdf_exports": [],
            "audit_logs": [],
        }
        self.storage = _S()
        self._c: dict[str, int] = {}

    def table(self, name: str) -> _Q:
        return _Q(self.db, name)

    def rpc(self, _fn: str, params: dict[str, Any]) -> _Rpc:
        oid = str(params["p_org_id"])
        self._c[oid] = self._c.get(oid, 0) + 1
        return _Rpc(f"TR-{self._c[oid]:04d}")


class _ScenarioExtractor:
    def extract(self, document_text: str, hint_category: str | None = None) -> GeminiExtractionOutput:
        if hint_category == "purchase_order":
            return GeminiExtractionOutput.model_validate(
                {
                    "detected_doc_type": "purchase_order",
                    "classification_confidence": 0.96,
                    "fields": {"po_number": "PO-001", "buyer_name": "XYZ Industries", "po_date": "2026-12-01", "ordered_quantity": 100, "total_amount": 50000, "currency": "INR"},
                }
            )
        if hint_category == "delivery_challan":
            return GeminiExtractionOutput.model_validate(
                {
                    "detected_doc_type": "delivery_challan",
                    "classification_confidence": 0.95,
                    "fields": {"dc_number": "DC-001", "related_po_number": "PO-001", "buyer_name": "XYZ Industries", "delivery_date": "2026-12-04", "delivered_quantity": 100},
                }
            )
        if hint_category == "acceptance_record":
            return GeminiExtractionOutput.model_validate(
                {
                    "detected_doc_type": "acceptance_record",
                    "classification_confidence": 0.94,
                    "fields": {"acceptance_reference": "AR-001", "related_po_number": "PO-001", "related_dc_number": "DC-001", "buyer_name": "XYZ Industries", "acceptance_date": "2026-12-05", "accepted_quantity": 90},
                }
            )
        if hint_category == "invoice":
            return GeminiExtractionOutput.model_validate(
                {
                    "detected_doc_type": "invoice",
                    "classification_confidence": 0.97,
                    "fields": {"invoice_number": "INV-001", "related_po_number": "PO-001", "buyer_name": "XYZ Industries", "invoice_date": "2026-12-06", "due_date": "2026-12-30", "invoiced_quantity": 100, "total_amount": 50000, "currency": "INR"},
                }
            )
        return GeminiExtractionOutput.model_validate(
            {
                "detected_doc_type": "payment_record",
                "classification_confidence": 0.96,
                "fields": {"payment_reference": "UTR-30K", "related_invoice_number": "INV-001", "buyer_name": "XYZ Industries", "payment_date": "2026-12-12", "amount_paid": 30000, "currency": "INR"},
            }
        )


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


def test_complete_end_to_end_demo_workflow_and_isolation() -> None:
    fake_db = _DB()
    settings = _settings()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        uid_a = str(uuid.uuid4())
        tok_a = {"Authorization": f"Bearer {_jwt(uid_a, 'owner@supplier.in')}"}
        tok_b = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 'other@org.in')}"}

        # Bootstrap two organizations
        org_a = client.post("/api/v1/organizations/bootstrap", headers=tok_a, json={"organization_name": "Supplier A"}).json()["organization"]["organization_id"]
        client.post("/api/v1/organizations/bootstrap", headers=tok_b, json={"organization_name": "Other Org"})

        # 1. Create Buyer: XYZ Industries
        buyer = client.post("/api/v1/counterparties", headers=tok_a, json={"name": "XYZ Industries", "company_name": "XYZ Industries Pvt Ltd"}).json()
        buyer_id = buyer["id"]

        # 2. Create Transaction: Industrial Components Supply -> TR-0001
        chain = client.post(
            "/api/v1/chains",
            headers=tok_a,
            json={"counterparty_id": buyer_id, "title": "Industrial Components Supply", "transaction_date": "2026-12-01", "expected_amount": 50000, "status": "active"},
        ).json()
        chain_id = chain["id"]
        assert chain["chain_code"] == "TR-0001"

        # 3–7. Upload all 5 documents
        categories = [
            ("purchase_order", "po.pdf", "PURCHASE ORDER PO-001\nBuyer: XYZ Industries\nQuantity: 100 units\nTotal: INR 50000"),
            ("delivery_challan", "dc.pdf", "DELIVERY CHALLAN DC-001\nRef PO: PO-001\nBuyer: XYZ Industries\nDelivered: 100 units"),
            ("acceptance_record", "ar.pdf", "ACCEPTANCE RECORD AR-001\nRef PO: PO-001\nRef DC: DC-001\nAccepted: 90 units"),
            ("invoice", "inv.pdf", "TAX INVOICE INV-001\nRef PO: PO-001\nBuyer: XYZ Industries\nQty: 100 units Total: INR 50000"),
            ("payment_record", "pay.pdf", "PAYMENT RECORD UTR-30K\nInvoice: INV-001\nBuyer: XYZ Industries\nAmount Paid: INR 30000"),
        ]
        doc_ids: dict[str, str] = {}
        svc = ExtractionService(fake_db, settings, ai_extractor=_ScenarioExtractor())  # type: ignore[arg-type]

        for cat, fname, txt in categories:
            up = client.post(
                "/api/v1/documents/upload",
                headers=tok_a,
                data={"chain_id": chain_id, "category": cat},
                files={"file": (fname, _make_pdf(txt), "application/pdf")},
            )
            assert up.status_code == 201
            doc_id = up.json()["id"]
            doc_ids[cat] = doc_id

            # 8–10. Extract & verify each document
            svc.run_extraction(org_a, uid_a, doc_id)
            ver = client.post(f"/api/v1/documents/{doc_id}/verify", headers=tok_a, json={"note": "Verified"})
            assert ver.status_code == 200
            assert ver.json()["verification_status"] == "verified"

        # 11–13. Auto-match, confirm all suggested links, fetch Evidence Graph
        suggested = client.post(f"/api/v1/chains/{chain_id}/match-documents", headers=tok_a)
        assert suggested.status_code == 200
        assert len(suggested.json()) >= 4
        for lk in suggested.json():
            c = client.patch(f"/api/v1/evidence-links/{lk['id']}", headers=tok_a, json={"status": "confirmed"})
            assert c.status_code == 200

        graph = client.get(f"/api/v1/chains/{chain_id}/evidence-graph", headers=tok_a)
        assert graph.status_code == 200
        assert len(graph.json()["nodes"]) == 5
        assert graph.json()["missing_categories"] == []

        # 14. Reconcile & assert exact mandatory demo results
        rec = client.post(f"/api/v1/chains/{chain_id}/reconcile", headers=tok_a).json()
        by_key = {c["key"]: c for c in rec["comparisons"]}
        assert by_key["po_vs_dc"]["status"] == "matched"
        assert by_key["po_vs_dc"]["difference"] == "0 units"
        assert by_key["dc_vs_ar"]["difference"] == "10 units"
        assert by_key["ar_vs_inv"]["difference"] == "10 units"
        assert rec["financial_summary"]["invoice_total"] == 50000.0
        assert rec["financial_summary"]["verified_payments"] == 30000.0
        assert rec["financial_summary"]["outstanding_balance"] == 20000.0

        # 15. Receivables summary
        recv = client.get("/api/v1/receivables/summary", headers=tok_a).json()
        assert recv["total_invoiced_amount"] == 50000.0
        assert recv["total_verified_payments"] == 30000.0
        assert recv["total_outstanding_receivables"] == 20000.0

        # 16–17. Generate & download Evidence Passport PDF
        passport = client.post(f"/api/v1/chains/{chain_id}/evidence-passport", headers=tok_a)
        assert passport.status_code == 201
        report_id = passport.json()["id"]
        dl = client.get(f"/api/v1/evidence-passports/{report_id}/download", headers=tok_a)
        assert dl.status_code == 200
        assert "download=1" in dl.json()["download_url"]

        # Two-organization isolation across EVERY module
        assert client.get(f"/api/v1/counterparties/{buyer_id}", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/chains/{chain_id}", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/documents/{doc_ids['invoice']}", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/documents/{doc_ids['invoice']}/extraction", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/chains/{chain_id}/evidence-graph", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/chains/{chain_id}/reconciliation", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/receivables/invoices/{doc_ids['invoice']}", headers=tok_b).status_code == 404
        assert client.get(f"/api/v1/evidence-passports/{report_id}/download", headers=tok_b).status_code == 404
    finally:
        app.dependency_overrides.clear()
