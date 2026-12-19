"""Orchestrates OCR, Gemini extraction, hash caching, traceability, and human verification."""

from datetime import datetime, timezone
import hashlib
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.core.config import Settings
from app.schemas.extraction import (
    CONFIDENCE_REVIEW_THRESHOLD,
    DocumentExtractionResponse,
    ExtractedFieldTrace,
    ExtractedLineItem,
    ExtractionJobResponse,
    ExtractionPatchRequest,
    VerificationActionRequest,
)
from app.services.extractor import AIExtractionError, GeminiExtractor
from app.services.ocr import OCRConfigurationError, extract_text_from_document

logger = logging.getLogger("tracex.extraction")


def _job_to_response(row: dict[str, Any]) -> ExtractionJobResponse:
    return ExtractionJobResponse(
        id=str(row["id"]),
        document_id=str(row["document_id"]),
        status=str(row["status"]),
        provider=str(row.get("provider") or "gemini"),
        model_name=row.get("model_name"),
        extraction_method=row.get("extraction_method"),
        page_count=int(row.get("page_count") or 0),
        detected_doc_type=row.get("detected_doc_type"),
        classification_confidence=(
            float(row["classification_confidence"])
            if row.get("classification_confidence") is not None
            else None
        ),
        is_cached=bool(row.get("is_cached", False)),
        warnings=list(row.get("warnings") or []),
        missing_fields=list(row.get("missing_fields") or []),
        error_message=row.get("error_message"),
        created_at=str(row["created_at"]) if row.get("created_at") else None,
    )


class ExtractionService:
    """Organization-scoped extraction pipeline and human verification service."""

    def __init__(
        self,
        supabase: Client,
        settings: Settings,
        ai_extractor: GeminiExtractor | None = None,
    ) -> None:
        self._supabase = supabase
        self._settings = settings
        self._bucket = settings.SUPABASE_STORAGE_BUCKET
        self._ai_extractor = ai_extractor or GeminiExtractor(settings)

    def _get_doc(self, org_id: str, document_id: str) -> dict[str, Any]:
        res = (
            self._supabase.table("documents")
            .select("*")
            .eq("id", document_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found in this organization.",
            )
        return res.data[0]

    def _log_audit(
        self,
        org_id: str,
        actor_id: str,
        chain_id: str | None,
        action: str,
        details: dict[str, Any],
    ) -> None:
        try:
            self._supabase.table("audit_logs").insert(
                {
                    "organization_id": org_id,
                    "chain_id": chain_id,
                    "actor_id": actor_id,
                    "action": action,
                    "details": details,
                }
            ).execute()
        except Exception as exc:
            logger.warning("Audit log write failed for %s: %s", action, exc)

    def _download_storage_bytes(self, storage_path: str) -> bytes:
        try:
            data = self._supabase.storage.from_(self._bucket).download(storage_path)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to download original document bytes from Storage.",
            ) from exc
        if not isinstance(data, (bytes, bytearray)):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Storage returned invalid file content.",
            )
        return bytes(data)

    def run_extraction(
        self,
        org_id: str,
        actor_id: str,
        document_id: str,
        force_reprocess: bool = False,
    ) -> DocumentExtractionResponse:
        doc = self._get_doc(org_id, document_id)

        # Prevent duplicate concurrent processing jobs
        existing_jobs_res = (
            self._supabase.table("extraction_jobs")
            .select("*")
            .eq("organization_id", org_id)
            .eq("document_id", document_id)
            .execute()
        )
        existing_jobs: list[dict[str, Any]] = sorted(
            list(existing_jobs_res.data or []),
            key=lambda r: str(r.get("created_at") or ""),
            reverse=True,
        )
        if not force_reprocess and existing_jobs and existing_jobs[0].get("status") == "processing":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An extraction job is already processing for this document.",
            )

        content = self._download_storage_bytes(str(doc["storage_path"]))
        file_hash = hashlib.sha256(content).hexdigest()

        # Cost control: reuse cached result when same file hash already succeeded
        if not force_reprocess:
            cached = next(
                (
                    j
                    for j in existing_jobs
                    if j.get("file_hash") == file_hash
                    and j.get("status") in {"extraction_completed", "review_required", "verified"}
                ),
                None,
            )
            if cached is not None:
                return self.get_extraction(org_id, document_id)

        # Create processing job record
        job_insert = (
            self._supabase.table("extraction_jobs")
            .insert(
                {
                    "organization_id": org_id,
                    "document_id": document_id,
                    "file_hash": file_hash,
                    "provider": "gemini",
                    "model_name": self._settings.GEMINI_MODEL,
                    "status": "processing",
                    "started_by": actor_id,
                }
            )
            .execute()
        )
        job_id = str(job_insert.data[0]["id"])
        self._supabase.table("documents").update(
            {"status": "processing", "file_hash": file_hash, "error_message": None}
        ).eq("id", document_id).eq("organization_id", org_id).execute()

        # Stage 1: Native PDF / OCR / CSV text extraction
        try:
            text_result = extract_text_from_document(
                content=content,
                mime_type=str(doc["mime_type"]),
                tesseract_cmd=self._settings.TESSERACT_CMD,
                max_pages=self._settings.EXTRACTION_MAX_PAGES,
            )
        except (OCRConfigurationError, ValueError, RuntimeError) as exc:
            err_msg = str(exc)
            self._mark_failed(org_id, document_id, job_id, err_msg)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE
                if isinstance(exc, OCRConfigurationError)
                else status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=err_msg,
            ) from exc

        self._supabase.table("extraction_jobs").update(
            {
                "status": "text_extracted",
                "extraction_method": text_result.method,
                "page_count": text_result.page_count,
            }
        ).eq("id", job_id).eq("organization_id", org_id).execute()

        self._supabase.table("documents").update(
            {"status": "text_extracted", "ocr_text": text_result.full_text[:100000]}
        ).eq("id", document_id).eq("organization_id", org_id).execute()

        # Stage 2: Gemini structured extraction
        try:
            ai_result = self._ai_extractor.extract(
                document_text=text_result.full_text,
                hint_category=str(doc.get("doc_type") or ""),
            )
        except AIExtractionError as exc:
            err_msg = str(exc)
            self._mark_failed(org_id, document_id, job_id, err_msg)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE
                if "not configured" in err_msg.lower()
                else status.HTTP_502_BAD_GATEWAY,
                detail=err_msg,
            ) from exc

        # Combine warnings and decide whether review is required
        combined_warnings = list(text_result.warnings) + list(ai_result.warnings)
        needs_review = (
            ai_result.classification_confidence < CONFIDENCE_REVIEW_THRESHOLD
            or bool(ai_result.missing_fields)
            or ai_result.detected_doc_type != str(doc.get("doc_type"))
        )
        final_status = "review_required" if needs_review else "extraction_completed"

        payload_json = {
            "fields": ai_result.fields,
            "document_references": ai_result.document_references,
            "line_items": [li.model_dump() for li in ai_result.line_items],
        }

        self._supabase.table("extraction_jobs").update(
            {
                "status": final_status,
                "detected_doc_type": ai_result.detected_doc_type,
                "classification_confidence": ai_result.classification_confidence,
                "extracted_payload": payload_json,
                "warnings": combined_warnings,
                "missing_fields": ai_result.missing_fields,
                "error_message": None,
            }
        ).eq("id", job_id).eq("organization_id", org_id).execute()

        # Store field-level traceability records
        for trace in ai_result.field_traces:
            self._supabase.table("extracted_fields").insert(
                {
                    "organization_id": org_id,
                    "document_id": document_id,
                    "job_id": job_id,
                    "field_name": trace.field_name,
                    "field_value": trace.field_value,
                    "page_number": trace.page_number,
                    "source_snippet": trace.source_snippet,
                    "confidence": trace.confidence,
                    "is_corrected": False,
                }
            ).execute()

        # Replace document_line_items with newly extracted items
        self._supabase.table("document_line_items").delete().eq(
            "document_id", document_id
        ).eq("organization_id", org_id).execute()
        for idx, item in enumerate(ai_result.line_items):
            self._supabase.table("document_line_items").insert(
                {
                    "organization_id": org_id,
                    "document_id": document_id,
                    "line_index": item.line_index if item.line_index is not None else idx,
                    "sku_or_code": item.sku_or_code,
                    "description": item.description,
                    "hsn_sac": item.hsn_sac,
                    "quantity": item.quantity,
                    "unit": item.unit,
                    "unit_price": item.unit_price,
                    "tax_rate": item.tax_rate,
                    "line_total": item.line_total,
                }
            ).execute()

        # Update document summary fields (keep original uploaded category intact unless verified)
        doc_update: dict[str, Any] = {
            "status": final_status,
            "detected_doc_type": ai_result.detected_doc_type,
            "extraction_confidence": ai_result.classification_confidence,
            "extracted_json": payload_json,
            "verification_status": "pending",
            "error_message": None,
        }
        doc_num = (
            ai_result.fields.get("po_number")
            or ai_result.fields.get("dc_number")
            or ai_result.fields.get("acceptance_reference")
            or ai_result.fields.get("invoice_number")
            or ai_result.fields.get("payment_reference")
        )
        if doc_num:
            doc_update["document_number"] = str(doc_num)

        self._supabase.table("documents").update(doc_update).eq("id", document_id).eq(
            "organization_id", org_id
        ).execute()

        self._log_audit(
            org_id,
            actor_id,
            str(doc["chain_id"]) if doc.get("chain_id") else None,
            "document.extracted",
            {
                "document_id": document_id,
                "job_id": job_id,
                "detected_doc_type": ai_result.detected_doc_type,
                "status": final_status,
                "method": text_result.method,
            },
        )
        return self.get_extraction(org_id, document_id)

    def _mark_failed(self, org_id: str, document_id: str, job_id: str, message: str) -> None:
        self._supabase.table("extraction_jobs").update(
            {"status": "failed", "error_message": message}
        ).eq("id", job_id).eq("organization_id", org_id).execute()
        self._supabase.table("documents").update(
            {"status": "failed", "error_message": message}
        ).eq("id", document_id).eq("organization_id", org_id).execute()

    def get_extraction(self, org_id: str, document_id: str) -> DocumentExtractionResponse:
        doc = self._get_doc(org_id, document_id)

        jobs_res = (
            self._supabase.table("extraction_jobs")
            .select("*")
            .eq("organization_id", org_id)
            .eq("document_id", document_id)
            .execute()
        )
        jobs = sorted(
            list(jobs_res.data or []),
            key=lambda r: str(r.get("created_at") or ""),
            reverse=True,
        )
        latest = jobs[0] if jobs else None

        traces: list[ExtractedFieldTrace] = []
        if latest:
            fields_res = (
                self._supabase.table("extracted_fields")
                .select("*")
                .eq("organization_id", org_id)
                .eq("job_id", str(latest["id"]))
                .execute()
            )
            for f in fields_res.data or []:
                traces.append(
                    ExtractedFieldTrace(
                        field_name=str(f["field_name"]),
                        field_value=f.get("field_value"),
                        page_number=f.get("page_number"),
                        source_snippet=f.get("source_snippet"),
                        confidence=float(f["confidence"]) if f.get("confidence") is not None else None,
                        is_corrected=bool(f.get("is_corrected", False)),
                    )
                )

        li_res = (
            self._supabase.table("document_line_items")
            .select("*")
            .eq("organization_id", org_id)
            .eq("document_id", document_id)
            .execute()
        )
        line_items = [
            ExtractedLineItem(
                line_index=int(li.get("line_index") or 0),
                sku_or_code=li.get("sku_or_code"),
                description=str(li["description"]),
                hsn_sac=li.get("hsn_sac"),
                quantity=float(li.get("quantity") or 0),
                unit=li.get("unit"),
                unit_price=float(li.get("unit_price") or 0),
                tax_rate=float(li.get("tax_rate") or 0),
                line_total=float(li.get("line_total") or 0),
            )
            for li in sorted(li_res.data or [], key=lambda x: int(x.get("line_index") or 0))
        ]

        extracted_json = doc.get("extracted_json") or {}
        if not isinstance(extracted_json, dict):
            extracted_json = {}

        ocr_text = doc.get("ocr_text")
        ocr_preview = str(ocr_text)[:2000] if ocr_text else None

        return DocumentExtractionResponse(
            document_id=str(doc["id"]),
            document_status=str(doc.get("status") or "uploaded"),
            verification_status=str(doc.get("verification_status") or "pending"),
            doc_type=str(doc["doc_type"]),
            detected_doc_type=doc.get("detected_doc_type"),
            classification_confidence=(
                float(doc["extraction_confidence"])
                if doc.get("extraction_confidence") is not None
                else None
            ),
            latest_job=_job_to_response(latest) if latest else None,
            fields=dict(extracted_json.get("fields") or {}),
            field_traces=traces,
            line_items=line_items,
            warnings=list(latest.get("warnings") or []) if latest else [],
            missing_fields=list(latest.get("missing_fields") or []) if latest else [],
            history=[_job_to_response(j) for j in jobs],
            ocr_preview=ocr_preview,
            verified_at=str(doc["verified_at"]) if doc.get("verified_at") else None,
            verification_note=doc.get("verification_note"),
        )

    def patch_extraction(
        self,
        org_id: str,
        actor_id: str,
        document_id: str,
        payload: ExtractionPatchRequest,
    ) -> DocumentExtractionResponse:
        doc = self._get_doc(org_id, document_id)
        extracted_json = dict(doc.get("extracted_json") or {})
        now_iso = datetime.now(timezone.utc).isoformat()

        if payload.fields is not None:
            merged_fields = dict(extracted_json.get("fields") or {})
            merged_fields.update(payload.fields)
            extracted_json["fields"] = merged_fields

        if payload.line_items is not None:
            extracted_json["line_items"] = [li.model_dump() for li in payload.line_items]
            self._supabase.table("document_line_items").delete().eq(
                "document_id", document_id
            ).eq("organization_id", org_id).execute()
            for idx, item in enumerate(payload.line_items):
                self._supabase.table("document_line_items").insert(
                    {
                        "organization_id": org_id,
                        "document_id": document_id,
                        "line_index": idx,
                        "sku_or_code": item.sku_or_code,
                        "description": item.description,
                        "hsn_sac": item.hsn_sac,
                        "quantity": item.quantity,
                        "unit": item.unit,
                        "unit_price": item.unit_price,
                        "tax_rate": item.tax_rate,
                        "line_total": item.line_total,
                    }
                ).execute()

        doc_updates: dict[str, Any] = {
            "extracted_json": extracted_json,
            "status": "review_required",
        }
        if payload.detected_doc_type is not None:
            doc_updates["detected_doc_type"] = payload.detected_doc_type
            doc_updates["doc_type"] = payload.detected_doc_type
        if payload.note is not None:
            doc_updates["verification_note"] = payload.note

        self._supabase.table("documents").update(doc_updates).eq("id", document_id).eq(
            "organization_id", org_id
        ).execute()

        # Mark edited field traces as corrected on latest job
        current = self.get_extraction(org_id, document_id)
        if payload.fields and current.latest_job:
            for field_name, val in payload.fields.items():
                self._supabase.table("extracted_fields").update(
                    {
                        "field_value": str(val) if val is not None else None,
                        "is_corrected": True,
                        "corrected_by": actor_id,
                        "corrected_at": now_iso,
                    }
                ).eq("job_id", current.latest_job.id).eq("field_name", field_name).eq(
                    "organization_id", org_id
                ).execute()

        self._log_audit(
            org_id,
            actor_id,
            str(doc["chain_id"]) if doc.get("chain_id") else None,
            "document.extraction_corrected",
            {"document_id": document_id, "fields": sorted((payload.fields or {}).keys())},
        )
        return self.get_extraction(org_id, document_id)

    def verify_document(
        self,
        org_id: str,
        actor_id: str,
        document_id: str,
        payload: VerificationActionRequest,
    ) -> DocumentExtractionResponse:
        doc = self._get_doc(org_id, document_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        updates: dict[str, Any] = {
            "status": "verified",
            "verification_status": "verified",
            "verified_by": actor_id,
            "verified_at": now_iso,
            "verification_note": payload.note,
        }
        if payload.confirmed_doc_type:
            updates["doc_type"] = payload.confirmed_doc_type
            updates["detected_doc_type"] = payload.confirmed_doc_type

        self._supabase.table("documents").update(updates).eq("id", document_id).eq(
            "organization_id", org_id
        ).execute()

        current = self.get_extraction(org_id, document_id)
        if current.latest_job:
            self._supabase.table("extraction_jobs").update({"status": "verified"}).eq(
                "id", current.latest_job.id
            ).eq("organization_id", org_id).execute()

        self._log_audit(
            org_id,
            actor_id,
            str(doc["chain_id"]) if doc.get("chain_id") else None,
            "document.verified",
            {"document_id": document_id, "note": payload.note},
        )
        return self.get_extraction(org_id, document_id)

    def reject_document(
        self,
        org_id: str,
        actor_id: str,
        document_id: str,
        payload: VerificationActionRequest,
    ) -> DocumentExtractionResponse:
        doc = self._get_doc(org_id, document_id)
        updates: dict[str, Any] = {
            "status": "rejected",
            "verification_status": "rejected",
            "verification_note": payload.note,
        }
        self._supabase.table("documents").update(updates).eq("id", document_id).eq(
            "organization_id", org_id
        ).execute()

        current = self.get_extraction(org_id, document_id)
        if current.latest_job:
            self._supabase.table("extraction_jobs").update({"status": "rejected"}).eq(
                "id", current.latest_job.id
            ).eq("organization_id", org_id).execute()

        self._log_audit(
            org_id,
            actor_id,
            str(doc["chain_id"]) if doc.get("chain_id") else None,
            "document.extraction_rejected",
            {"document_id": document_id, "note": payload.note},
        )
        return self.get_extraction(org_id, document_id)
