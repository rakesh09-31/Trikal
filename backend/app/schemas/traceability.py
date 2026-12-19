"""Pydantic schemas for Phase K: Canonical Evidence Nodes, Relationships, Completeness & Passport Snapshots."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class EvidenceNodeCreate(BaseModel):
    chain_id: str | None = None
    evidence_category: str = Field(..., min_length=2, max_length=80)
    source_module: str = Field(..., min_length=2, max_length=80)
    source_record_type: str = Field(..., min_length=2, max_length=80)
    source_record_id: str
    title: str = Field(..., min_length=2, max_length=250)
    description: str | None = None
    verification_status: Literal["verified", "pending", "missing", "disputed", "rejected", "not_applicable"] = "pending"
    provenance: Literal["system", "manual", "uploaded", "ai_generated", "external_api"] = "system"
    is_ai_generated: bool = False
    confidentiality: Literal["shared", "internal", "restricted"] = "shared"
    related_document_id: str | None = None
    document_version: int = Field(default=1, ge=1)
    file_hash: str | None = None
    event_timestamp: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceRelationshipCreate(BaseModel):
    chain_id: str | None = None
    source_node_id: str
    target_node_id: str
    relationship_type: str = Field(..., min_length=2, max_length=80)
    status: Literal["confirmed", "suggested", "rejected", "disputed"] = "suggested"
    confidence: float | None = Field(default=None, ge=0, le=1)
    explanation: str | None = None


class EvidenceRelationshipReview(BaseModel):
    status: Literal["confirmed", "rejected", "disputed"]
    explanation: str | None = None


class EvidenceWaiverCreate(BaseModel):
    category: str = Field(..., min_length=2, max_length=80)
    reason: str = Field(..., min_length=3, max_length=500)


class IntegrityVerifyRequest(BaseModel):
    expected_sha256: str = Field(..., min_length=16, max_length=128)
    actual_content_base64: str = Field(..., min_length=1)
