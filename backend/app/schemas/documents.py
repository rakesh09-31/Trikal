"""Pydantic schemas for Phase 4 Document Management."""

from typing import Literal

from pydantic import BaseModel, Field

DocumentCategory = Literal[
    "purchase_order",
    "delivery_challan",
    "acceptance_record",
    "invoice",
    "payment_record",
    "other",
]

VerificationStatus = Literal["pending", "verified", "rejected"]
ProcessingStatus = Literal["uploaded", "processing", "extracted", "verified", "failed"]

CORE_EVIDENCE_CATEGORIES: tuple[DocumentCategory, ...] = (
    "purchase_order",
    "delivery_challan",
    "acceptance_record",
    "invoice",
    "payment_record",
)


class DocumentUpdate(BaseModel):
    doc_type: DocumentCategory | None = None
    verification_status: VerificationStatus | None = None
    document_number: str | None = Field(default=None, max_length=120)


class DocumentResponse(BaseModel):
    id: str
    organization_id: str
    chain_id: str | None = None
    chain_code: str | None = None
    chain_title: str | None = None
    doc_type: str
    file_name: str
    mime_type: str
    file_size_bytes: int
    status: str
    verification_status: str = "pending"
    document_number: str | None = None
    uploaded_by: str
    created_at: str | None = None
    updated_at: str | None = None
    signed_url: str | None = None
    signed_url_expires_in: int | None = None


class CategoryCoverageItem(BaseModel):
    category: DocumentCategory
    count: int
    state: Literal["missing", "uploaded", "multiple"]


class PaginatedDocuments(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    coverage: list[CategoryCoverageItem] = []


class SignedDownloadResponse(BaseModel):
    document_id: str
    file_name: str
    mime_type: str
    download_url: str
    expires_in: int
