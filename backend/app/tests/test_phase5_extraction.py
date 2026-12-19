"""Phase 5 tests for OCR/text extraction, Gemini validation, caching, verification, and isolation."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt
import pytest

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app
from app.schemas.extraction import GeminiExtractionOutput
from app.services.extractor import AIExtractionError, parse_and_validate_ai_json
from app.services.ocr import OCRConfigurationError, extract_text_from_document
from app.services.extraction_service import ExtractionService

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase5-tests"


def _make_native_pdf_bytes(text: str) -> bytes:
    """Build a valid minimal single-page native PDF containing extractable text without native DLLs."""
    escaped = (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\n", ") Tj T* (")
    )
    stream = f"BT /F1 12 Tf 50 750 Td 14 TL ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)


class _FakeResult:
    def __init__(self, data: Any) -> None:
        self.data = data


class _FakeBucket:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def upload(self, path: str, file: bytes, file_options: dict[str, Any] | None = None) -> dict[str, Any]:
        self.objects[path] = file
        return {"path": path}

    def download(self, path: str) -> bytes:
        if path not in self.objects:
            raise FileNotFoundError(path)
        return self.objects[path]

    def create_signed_url(self, path: str, expires_in: int, options: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"signedURL": f"https://storage.local/sign/{path}?exp={expires_in}"}

    def remove(self, paths: list[str]) -> list[dict[str, Any]]:
        for p in paths:
            self.objects.pop(p, None)
        return []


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
            "extraction_jobs": [],
            "extracted_fields": [],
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


class _MockAIExtractor:
    def __init__(self, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    def extract(self, document_text: str, hint_category: str | None = None) -> GeminiExtractionOutput:
        self.calls += 1
        if self.fail:
            raise AIExtractionError("Simulated Gemini rate limit")
        return GeminiExtractionOutput.model_validate(
            {
                "detected_doc_type": "purchase_order",
                "classification_confidence": 0.94,
                "fields": {
                    "po_number": "PO-2026-101",
                    "buyer_name": "Patel Industries",
                    "supplier_name": "Apex Precision",
                    "po_date": "2026-12-19",
                    "total_amount": 50000.0,
                    "currency": "INR",
                },
                "field_traces": [
                    {
                        "field_name": "po_number",
                        "field_value": "PO-2026-101",
                        "page_number": 1,
                        "source_snippet": "PO Number: PO-2026-101",
                        "confidence": 0.98,
                    }
                ],
                "line_items": [
                    {
                        "line_index": 0,
                        "description": "CNC Shaft",
                        "quantity": 10,
                        "unit": "pcs",
                        "unit_price": 5000.0,
                        "tax_rate": 18.0,
                        "line_total": 50000.0,
                    }
                ],
                "document_references": {"po_number": "PO-2026-101"},
                "missing_fields": [],
                "warnings": [],
            }
        )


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
        TESSERACT_CMD=r"C:\nonexistent\tesseract.exe",
    )


def test_native_pdf_and_csv_text_extraction_and_missing_tesseract() -> None:
    pdf_bytes = _make_native_pdf_bytes(
        "PURCHASE ORDER\nPO Number: PO-2026-101\nBuyer: Patel Industries\nTotal: INR 50000"
    )
    res_pdf = extract_text_from_document(pdf_bytes, "application/pdf", r"C:\nonexistent\tesseract.exe")
    assert res_pdf.method == "pdf_native"
    assert "PO-2026-101" in res_pdf.full_text

    res_csv = extract_text_from_document(b"item,qty,rate\nBolt,10,50\n", "text/csv", r"C:\nonexistent\tesseract.exe")
    assert res_csv.method == "csv_direct"
    assert "Bolt" in res_csv.full_text

    with pytest.raises(OCRConfigurationError):
        extract_text_from_document(b"\x89PNG\r\n\x1a\nfake", "image/png", r"C:\nonexistent\tesseract.exe")


def test_ai_json_validation_and_missing_fields() -> None:
    valid = parse_and_validate_ai_json(
        '```json\n{"detected_doc_type":"invoice","classification_confidence":0.8,"fields":{"invoice_number":"INV-1"}}\n```'
    )
    assert valid.detected_doc_type == "invoice"
    assert "related_po_number" in valid.missing_fields
    assert "total_amount" in valid.missing_fields

    with pytest.raises(AIExtractionError):
        parse_and_validate_ai_json("not valid json {{{")


def test_extraction_service_caching_correction_verification_and_isolation() -> None:
    fake_db = _FakeSupabase()
    settings = _override_settings()
    mock_ai = _MockAIExtractor()

    app.dependency_overrides[get_settings] = lambda: settings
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
            json={"counterparty_id": buyer_a, "title": "Order 1", "transaction_date": "2026-12-19"},
        ).json()["id"]

        pdf_bytes = _make_native_pdf_bytes(
            "PURCHASE ORDER\nPO Number: PO-2026-101\nBuyer: Patel Industries\nSupplier: Apex Precision\nTotal: 50000 INR"
        )
        doc_id = client.post(
            "/api/v1/documents/upload",
            headers=tok_a,
            data={"chain_id": chain_a, "category": "purchase_order"},
            files={"file": ("po.pdf", pdf_bytes, "application/pdf")},
        ).json()["id"]

        svc = ExtractionService(fake_db, settings, ai_extractor=mock_ai)  # type: ignore[arg-type]

        # First run calls AI once
        out1 = svc.run_extraction(org_a, uid_a, doc_id, force_reprocess=False)
        assert out1.document_status == "extraction_completed"
        assert out1.fields["po_number"] == "PO-2026-101"
        assert len(out1.line_items) == 1
        assert len(out1.field_traces) == 1
        assert mock_ai.calls == 1

        # Second run hits hash cache (AI not called again)
        svc.run_extraction(org_a, uid_a, doc_id, force_reprocess=False)
        assert mock_ai.calls == 1

        # Force reprocess calls AI again
        svc.run_extraction(org_a, uid_a, doc_id, force_reprocess=True)
        assert mock_ai.calls == 2

        # Human correction via API
        patched = client.patch(
            f"/api/v1/documents/{doc_id}/extraction",
            headers=tok_a,
            json={"fields": {"total_amount": "52000.00"}, "note": "Updated freight"},
        )
        assert patched.status_code == 200
        assert patched.json()["fields"]["total_amount"] == "52000.00"

        # Explicit verification via API
        verified = client.post(
            f"/api/v1/documents/{doc_id}/verify",
            headers=tok_a,
            json={"note": "Checked against PO copy"},
        )
        assert verified.status_code == 200
        assert verified.json()["verification_status"] == "verified"

        # Cross-org isolation: Org B cannot read extraction or verify Org A's doc
        assert client.get(f"/api/v1/documents/{doc_id}/extraction", headers=tok_b).status_code == 404
        assert client.post(f"/api/v1/documents/{doc_id}/verify", headers=tok_b, json={}).status_code == 404

        # Rejection flow
        rejected = client.post(
            f"/api/v1/documents/{doc_id}/reject",
            headers=tok_a,
            json={"note": "Needs clearer scan"},
        )
        assert rejected.status_code == 200
        assert rejected.json()["verification_status"] == "rejected"
    finally:
        app.dependency_overrides.clear()
