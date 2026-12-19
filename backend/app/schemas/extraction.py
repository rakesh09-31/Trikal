"""Pydantic schemas for Phase 5 AI Document Extraction, Traceability, and Human Verification."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.documents import DocumentCategory

ExtractionStatus = Literal[
    "uploaded",
    "processing",
    "text_extracted",
    "extraction_completed",
    "review_required",
    "verified",
    "rejected",
    "failed",
]

CONFIDENCE_REVIEW_THRESHOLD = 0.75


class ExtractedLineItem(BaseModel):
    line_index: int = 0
    sku_or_code: str | None = None
    description: str
    hsn_sac: str | None = None
    quantity: float = 0.0
    unit: str | None = None
    unit_price: float = 0.0
    tax_rate: float = 0.0
    line_total: float = 0.0


class ExtractedFieldTrace(BaseModel):
    field_name: str
    field_value: str | None = None
    page_number: int | None = None
    source_snippet: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    is_corrected: bool = False


class GeminiExtractionOutput(BaseModel):
    """Structured JSON schema validated on Gemini responses."""

    detected_doc_type: DocumentCategory = "other"
    classification_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    fields: dict[str, Any] = Field(default_factory=dict)
    field_traces: list[ExtractedFieldTrace] = Field(default_factory=list)
    line_items: list[ExtractedLineItem] = Field(default_factory=list)
    document_references: dict[str, str | None] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ExtractionPatchRequest(BaseModel):
    detected_doc_type: DocumentCategory | None = None
    fields: dict[str, Any] | None = None
    line_items: list[ExtractedLineItem] | None = None
    note: str | None = Field(default=None, max_length=500)


class VerificationActionRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)
    confirmed_doc_type: DocumentCategory | None = None


class ExtractionJobResponse(BaseModel):
    id: str
    document_id: str
    status: str
    provider: str
    model_name: str | None = None
    extraction_method: str | None = None
    page_count: int = 0
    detected_doc_type: str | None = None
    classification_confidence: float | None = None
    is_cached: bool = False
    warnings: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    error_message: str | None = None
    created_at: str | None = None


class DocumentExtractionResponse(BaseModel):
    document_id: str
    document_status: str
    verification_status: str
    doc_type: str
    detected_doc_type: str | None = None
    classification_confidence: float | None = None
    latest_job: ExtractionJobResponse | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    field_traces: list[ExtractedFieldTrace] = Field(default_factory=list)
    line_items: list[ExtractedLineItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    history: list[ExtractionJobResponse] = Field(default_factory=list)
    ocr_preview: str | None = None
    verified_at: str | None = None
    verification_note: str | None = None
