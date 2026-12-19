"""Document validation, private Supabase Storage integration, and metadata service."""

import logging
import math
from pathlib import Path
import re
from typing import Any
import uuid

from fastapi import HTTPException, status
from supabase import Client

from app.core.config import Settings
from app.schemas.documents import (
    CORE_EVIDENCE_CATEGORIES,
    CategoryCoverageItem,
    DocumentCategory,
    DocumentResponse,
    DocumentUpdate,
    PaginatedDocuments,
    SignedDownloadResponse,
)

logger = logging.getLogger("tracex.documents")

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".jpg": {"image/jpeg", "image/jpg"},
    ".jpeg": {"image/jpeg", "image/jpg"},
    ".png": {"image/png"},
    ".csv": {"text/csv", "application/csv", "application/vnd.ms-excel", "text/plain"},
}

CANONICAL_MIME_BY_EXT: dict[str, str] = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".csv": "text/csv",
}

LEGACY_TO_CANONICAL_CATEGORY: dict[str, str] = {
    "PO": "purchase_order",
    "DC": "delivery_challan",
    "AR": "acceptance_record",
    "INV": "invoice",
    "PAY": "payment_record",
}

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw_name: str) -> str:
    """Prevent path traversal and strip unsafe characters from uploaded filenames."""
    base = Path(raw_name.replace("\\", "/")).name.strip()
    if not base or base in {".", ".."}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename contains no valid characters.",
        )
    return cleaned[:160]


def validate_file_content(
    filename: str,
    declared_mime: str | None,
    content: bytes,
    max_size_mb: int,
) -> tuple[str, str]:
    """Validate extension, size, non-empty content, MIME type, and actual file signature."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file type '{ext or 'unknown'}'. "
                "Allowed formats: PDF, JPG, JPEG, PNG, CSV."
            ),
        )

    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    max_bytes = max_size_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds the maximum allowed size of {max_size_mb} MB.",
        )

    # Check browser-provided MIME if present (reject obvious mismatches)
    if declared_mime:
        normalized_mime = declared_mime.split(";")[0].strip().lower()
        if (
            normalized_mime
            and normalized_mime != "application/octet-stream"
            and normalized_mime not in ALLOWED_EXTENSIONS[ext]
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Declared MIME type '{normalized_mime}' does not match extension '{ext}'."
                ),
            )

    # Validate actual file magic bytes / content signature
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PDF file signature.",
            )
    elif ext in {".jpg", ".jpeg"}:
        if not content.startswith(b"\xff\xd8\xff"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JPEG file signature.",
            )
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PNG file signature.",
            )
    elif ext == ".csv":
        if b"\x00" in content[:4096]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid CSV file: binary null bytes detected.",
            )
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                decoded = content.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid CSV text encoding.",
                ) from exc
        if not decoded.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file contains no readable data.",
            )

    return safe_name, CANONICAL_MIME_BY_EXT[ext]


def _normalize_category(doc_type: str) -> str:
    return LEGACY_TO_CANONICAL_CATEGORY.get(doc_type, doc_type)


def _extract_signed_url(raw_result: Any) -> str:
    if isinstance(raw_result, dict):
        url = raw_result.get("signedURL") or raw_result.get("signedUrl") or raw_result.get("signed_url")
        if url:
            return str(url)
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Supabase Storage did not return a signed URL.",
    )


class DocumentService:
    """Organization-scoped document upload, storage, and metadata service."""

    def __init__(self, supabase: Client, settings: Settings) -> None:
        self._supabase = supabase
        self._settings = settings
        self._bucket = settings.SUPABASE_STORAGE_BUCKET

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

    def _verify_chain_ownership(self, org_id: str, chain_id: str) -> dict[str, Any]:
        res = (
            self._supabase.table("transaction_chains")
            .select("id, chain_code, title")
            .eq("id", chain_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transaction chain does not exist in your organization.",
            )
        return res.data[0]

    def _chains_map(self, org_id: str) -> dict[str, dict[str, Any]]:
        res = (
            self._supabase.table("transaction_chains")
            .select("id, chain_code, title")
            .eq("organization_id", org_id)
            .execute()
        )
        return {str(r["id"]): r for r in (res.data or [])}

    def _create_signed_url(self, storage_path: str, download: bool = False) -> str:
        options = {"download": True} if download else None
        try:
            if options:
                result = self._supabase.storage.from_(self._bucket).create_signed_url(
                    storage_path, self._settings.SIGNED_URL_EXPIRES_SECONDS, options
                )
            else:
                result = self._supabase.storage.from_(self._bucket).create_signed_url(
                    storage_path, self._settings.SIGNED_URL_EXPIRES_SECONDS
                )
        except Exception as exc:
            logger.error("Failed to create signed URL for %s: %s", storage_path, exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to generate secure signed URL for document.",
            ) from exc
        return _extract_signed_url(result)

    def _to_response(
        self,
        row: dict[str, Any],
        chain_info: dict[str, Any] | None = None,
        signed_url: str | None = None,
    ) -> DocumentResponse:
        return DocumentResponse(
            id=str(row["id"]),
            organization_id=str(row["organization_id"]),
            chain_id=str(row["chain_id"]) if row.get("chain_id") else None,
            chain_code=str(chain_info["chain_code"]) if chain_info else None,
            chain_title=str(chain_info["title"]) if chain_info else None,
            doc_type=_normalize_category(str(row["doc_type"])),
            file_name=str(row["file_name"]),
            mime_type=str(row["mime_type"]),
            file_size_bytes=int(row["file_size_bytes"]),
            status=str(row.get("status") or "uploaded"),
            verification_status=str(row.get("verification_status") or "pending"),
            document_number=row.get("document_number"),
            uploaded_by=str(row["uploaded_by"]),
            created_at=str(row["created_at"]) if row.get("created_at") else None,
            updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
            signed_url=signed_url,
            signed_url_expires_in=(
                self._settings.SIGNED_URL_EXPIRES_SECONDS if signed_url else None
            ),
        )

    def _build_coverage(self, rows: list[dict[str, Any]]) -> list[CategoryCoverageItem]:
        counts: dict[str, int] = {cat: 0 for cat in CORE_EVIDENCE_CATEGORIES}
        for r in rows:
            cat = _normalize_category(str(r.get("doc_type") or ""))
            if cat in counts:
                counts[cat] += 1
        items: list[CategoryCoverageItem] = []
        for cat in CORE_EVIDENCE_CATEGORIES:
            c = counts[cat]
            state = "missing" if c == 0 else ("uploaded" if c == 1 else "multiple")
            items.append(CategoryCoverageItem(category=cat, count=c, state=state))
        return items

    def upload_document(
        self,
        org_id: str,
        actor_id: str,
        chain_id: str,
        category: DocumentCategory,
        filename: str,
        declared_mime: str | None,
        content: bytes,
    ) -> DocumentResponse:
        chain_info = self._verify_chain_ownership(org_id, chain_id)
        safe_name, canonical_mime = validate_file_content(
            filename=filename,
            declared_mime=declared_mime,
            content=content,
            max_size_mb=self._settings.MAX_UPLOAD_SIZE_MB,
        )

        document_id = str(uuid.uuid4())
        storage_path = f"{org_id}/{chain_id}/{document_id}/{safe_name}"

        # 1. Upload to private Supabase Storage bucket
        try:
            self._supabase.storage.from_(self._bucket).upload(
                path=storage_path,
                file=content,
                file_options={"content-type": canonical_mime, "upsert": "false"},
            )
        except Exception as exc:
            logger.error("Storage upload failed for %s: %s", storage_path, exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to store document in private Storage bucket.",
            ) from exc

        # 2. Insert metadata record; roll back Storage object if DB insert fails
        insert_payload = {
            "id": document_id,
            "organization_id": org_id,
            "chain_id": chain_id,
            "doc_type": category,
            "storage_bucket": self._bucket,
            "storage_path": storage_path,
            "file_name": safe_name,
            "mime_type": canonical_mime,
            "file_size_bytes": len(content),
            "status": "uploaded",
            "verification_status": "pending",
            "uploaded_by": actor_id,
        }
        try:
            res = self._supabase.table("documents").insert(insert_payload).execute()
            if not res.data:
                raise RuntimeError("Empty response from documents insert.")
            row = res.data[0]
        except Exception as exc:
            logger.error("DB insert failed after storage upload; rolling back %s: %s", storage_path, exc)
            try:
                self._supabase.storage.from_(self._bucket).remove([storage_path])
            except Exception as cleanup_exc:
                logger.error("Rollback storage removal failed for %s: %s", storage_path, cleanup_exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to save document metadata. Upload was rolled back.",
            ) from exc

        self._log_audit(
            org_id,
            actor_id,
            chain_id,
            "document.uploaded",
            {
                "document_id": document_id,
                "category": category,
                "file_name": safe_name,
                "file_size_bytes": len(content),
            },
        )
        return self._to_response(row, chain_info=chain_info)

    def list_documents(
        self,
        org_id: str,
        chain_id: str | None = None,
        category: DocumentCategory | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedDocuments:
        res = (
            self._supabase.table("documents")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        )
        all_rows: list[dict[str, Any]] = list(res.data or [])
        chains = self._chains_map(org_id)

        if chain_id:
            if chain_id not in chains:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Transaction chain not found in this organization.",
                )
            scoped_rows = [r for r in all_rows if str(r.get("chain_id") or "") == chain_id]
        else:
            scoped_rows = all_rows

        coverage = self._build_coverage(scoped_rows)

        rows = scoped_rows
        if category:
            rows = [r for r in rows if _normalize_category(str(r.get("doc_type") or "")) == category]

        if search and search.strip():
            needle = search.strip().lower()
            rows = [
                r
                for r in rows
                if needle in str(r.get("file_name") or "").lower()
                or needle in str(r.get("document_number") or "").lower()
                or needle in str(chains.get(str(r.get("chain_id") or ""), {}).get("chain_code") or "").lower()
            ]

        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        total = len(rows)
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        start = (page - 1) * page_size
        page_rows = rows[start : start + page_size]

        items = [
            self._to_response(r, chain_info=chains.get(str(r.get("chain_id") or "")))
            for r in page_rows
        ]
        return PaginatedDocuments(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            coverage=coverage,
        )

    def _get_row(self, org_id: str, document_id: str) -> dict[str, Any]:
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

    def get_document(self, org_id: str, document_id: str) -> DocumentResponse:
        row = self._get_row(org_id, document_id)
        chains = self._chains_map(org_id)
        signed_url = self._create_signed_url(str(row["storage_path"]), download=False)
        return self._to_response(
            row,
            chain_info=chains.get(str(row.get("chain_id") or "")),
            signed_url=signed_url,
        )

    def get_download_url(self, org_id: str, document_id: str) -> SignedDownloadResponse:
        row = self._get_row(org_id, document_id)
        url = self._create_signed_url(str(row["storage_path"]), download=True)
        return SignedDownloadResponse(
            document_id=str(row["id"]),
            file_name=str(row["file_name"]),
            mime_type=str(row["mime_type"]),
            download_url=url,
            expires_in=self._settings.SIGNED_URL_EXPIRES_SECONDS,
        )

    def update_document(
        self, org_id: str, actor_id: str, document_id: str, payload: DocumentUpdate
    ) -> DocumentResponse:
        existing = self._get_row(org_id, document_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            chains = self._chains_map(org_id)
            return self._to_response(existing, chain_info=chains.get(str(existing.get("chain_id") or "")))

        res = (
            self._supabase.table("documents")
            .update(updates)
            .eq("id", document_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found in this organization.",
            )
        self._log_audit(
            org_id,
            actor_id,
            str(existing["chain_id"]) if existing.get("chain_id") else None,
            "document.updated",
            {"document_id": document_id, "fields": sorted(updates.keys())},
        )
        chains = self._chains_map(org_id)
        return self._to_response(res.data[0], chain_info=chains.get(str(existing.get("chain_id") or "")))

    def delete_document(self, org_id: str, actor_id: str, document_id: str) -> dict[str, Any]:
        row = self._get_row(org_id, document_id)
        storage_path = str(row["storage_path"])

        # Remove Storage object first so DB deletion never silently orphans a file
        try:
            self._supabase.storage.from_(self._bucket).remove([storage_path])
        except Exception as exc:
            logger.error("Storage delete failed for %s: %s", storage_path, exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to delete document from Storage. Record was preserved.",
            ) from exc

        self._supabase.table("documents").delete().eq("id", document_id).eq(
            "organization_id", org_id
        ).execute()

        self._log_audit(
            org_id,
            actor_id,
            str(row["chain_id"]) if row.get("chain_id") else None,
            "document.deleted",
            {"document_id": document_id, "file_name": row.get("file_name")},
        )
        return {"deleted": True, "id": document_id}
