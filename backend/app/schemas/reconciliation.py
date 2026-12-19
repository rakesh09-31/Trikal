"""Pydantic schemas for Phase 6 Evidence Graph & Deterministic Reconciliation."""

from typing import Any, Literal

from pydantic import BaseModel, Field

LinkType = Literal["fulfills", "accepts", "bills", "settles"]
LinkStatus = Literal["confirmed", "suggested", "rejected"]
ReconciliationOverallStatus = Literal[
    "verified",
    "attention_required",
    "disputed",
    "incomplete_evidence",
]
DiscrepancySeverity = Literal["critical", "high", "medium", "informational"]
DiscrepancyReviewStatus = Literal["open", "reviewed", "resolved"]


class GraphNode(BaseModel):
    id: str
    doc_type: str
    document_number: str | None = None
    document_date: str | None = None
    file_name: str
    amount: float | None = None
    quantity: float | None = None
    currency: str = "INR"
    verification_status: str = "pending"
    status: str = "uploaded"
    is_missing_placeholder: bool = False


class EvidenceLinkResponse(BaseModel):
    id: str
    chain_id: str
    source_document_id: str
    target_document_id: str
    link_type: LinkType
    status: LinkStatus
    confidence: float | None = None
    reasons: list[str] = Field(default_factory=list)
    created_at: str | None = None
    reviewed_at: str | None = None


class EvidenceGraphResponse(BaseModel):
    chain_id: str
    chain_code: str
    nodes: list[GraphNode]
    links: list[EvidenceLinkResponse]
    missing_categories: list[str] = Field(default_factory=list)


class EvidenceLinkCreate(BaseModel):
    source_document_id: str
    target_document_id: str
    link_type: LinkType
    status: LinkStatus = "confirmed"
    reasons: list[str] = Field(default_factory=list)


class EvidenceLinkUpdate(BaseModel):
    status: LinkStatus
    explanation: str | None = Field(default=None, max_length=500)


class ComparisonPanel(BaseModel):
    key: str
    title: str
    source_label: str
    target_label: str
    expected_value: str | None = None
    actual_value: str | None = None
    difference: str | None = None
    status: Literal["matched", "discrepancy", "missing_evidence"]
    summary: str


class DiscrepancyResponse(BaseModel):
    id: str
    reconciliation_id: str
    chain_id: str
    comparison_type: str | None = None
    rule_code: str
    severity: DiscrepancySeverity
    message: str
    expected_value: str | None = None
    actual_value: str | None = None
    difference: str | None = None
    source_doc_id: str | None = None
    target_doc_id: str | None = None
    review_status: DiscrepancyReviewStatus = "open"
    resolved: bool = False
    resolution_note: str | None = None
    resolved_at: str | None = None


class DiscrepancyUpdate(BaseModel):
    review_status: DiscrepancyReviewStatus
    note: str = Field(..., min_length=2, max_length=1000)


class ReconciliationResponse(BaseModel):
    id: str
    chain_id: str
    overall_status: ReconciliationOverallStatus
    completeness_score: float
    matched_rules_count: int
    failed_rules_count: int
    comparisons: list[ComparisonPanel] = Field(default_factory=list)
    discrepancies: list[DiscrepancyResponse] = Field(default_factory=list)
    financial_summary: dict[str, Any] = Field(default_factory=dict)
    computed_at: str | None = None
