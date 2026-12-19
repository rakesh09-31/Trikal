"""Pydantic schemas for Phase C: Requirements, RFQs, Quotations, Negotiations & Awards."""

from typing import Any, Literal

from pydantic import BaseModel, Field

ReqStatus = Literal[
    "draft", "published", "receiving_quotations", "under_negotiation", "awarded", "closed", "cancelled", "expired"
]
RfqStatus = Literal[
    "draft", "published", "open", "closed", "under_evaluation", "awarded", "cancelled", "expired"
]
RfqVisibility = Literal["public", "invited", "connections"]
QuotationStatus = Literal[
    "draft", "submitted", "revised", "under_review", "negotiation", "accepted", "rejected", "withdrawn", "expired"
]


class RequirementItemIn(BaseModel):
    description: str = Field(..., min_length=1, max_length=300)
    specifications: str | None = None
    quantity: float = Field(..., gt=0)
    unit: str = "pcs"
    target_unit_price: float | None = Field(default=None, ge=0)


class RequirementCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = None
    category: str | None = None
    industry: str | None = None
    quantity: float | None = Field(default=None, ge=0)
    unit: str = "pcs"
    target_budget: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    delivery_location: str | None = None
    required_delivery_date: str | None = None
    preferred_payment_terms: str | None = None
    certifications_required: list[str] = Field(default_factory=list)
    visibility: Literal["public", "connections", "private"] = "public"
    deadline: str | None = None
    items: list[RequirementItemIn] = Field(default_factory=list)


class RequirementUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    category: str | None = None
    industry: str | None = None
    target_budget: float | None = Field(default=None, ge=0)
    delivery_location: str | None = None
    required_delivery_date: str | None = None
    deadline: str | None = None
    visibility: Literal["public", "connections", "private"] | None = None


class RfqItemIn(BaseModel):
    description: str = Field(..., min_length=1, max_length=300)
    specifications: str | None = None
    quantity: float = Field(..., gt=0)
    unit: str = "pcs"


class RfqCreate(BaseModel):
    requirement_id: str | None = None
    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = None
    industry: str | None = None
    visibility: RfqVisibility = "public"
    delivery_location: str | None = None
    required_delivery_date: str | None = None
    payment_terms: str | None = None
    submission_deadline: str | None = None
    currency: str = Field(default="INR", min_length=3, max_length=3)
    items: list[RfqItemIn] = Field(default_factory=list)


class RfqUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    visibility: RfqVisibility | None = None
    submission_deadline: str | None = None
    status: RfqStatus | None = None


class RfqInviteRequest(BaseModel):
    supplier_org_ids: list[str] = Field(..., min_length=1)


class QuotationItemIn(BaseModel):
    description: str = Field(..., min_length=1, max_length=300)
    quantity: float = Field(..., gt=0)
    unit: str = "pcs"
    unit_price: float = Field(..., ge=0)
    tax_rate: float = Field(default=0, ge=0, le=100)


class QuotationCreate(BaseModel):
    reference_number: str = Field(..., min_length=1, max_length=80)
    discount_amount: float = Field(default=0, ge=0)
    shipping_charges: float = Field(default=0, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    lead_time_days: int | None = Field(default=None, ge=0)
    payment_terms: str | None = None
    warranty_terms: str | None = None
    valid_until: str | None = None
    remarks: str | None = None
    submit_immediately: bool = False
    items: list[QuotationItemIn] = Field(..., min_length=1)


class QuotationReviseRequest(BaseModel):
    discount_amount: float = Field(default=0, ge=0)
    shipping_charges: float = Field(default=0, ge=0)
    lead_time_days: int | None = Field(default=None, ge=0)
    payment_terms: str | None = None
    remarks: str | None = None
    items: list[QuotationItemIn] = Field(..., min_length=1)


class NegotiationCreateRequest(BaseModel):
    proposed_price: float | None = Field(default=None, ge=0)
    proposed_lead_time_days: int | None = Field(default=None, ge=0)
    proposed_payment_terms: str | None = None
    message: str = Field(..., min_length=2, max_length=1500)


class NegotiationRespondRequest(BaseModel):
    status: Literal["accepted", "declined", "revised"]
    supplier_response: str = Field(..., min_length=1, max_length=1500)


class AwardRequest(BaseModel):
    quotation_id: str
    award_note: str | None = Field(default=None, max_length=1000)


class ComparisonRow(BaseModel):
    quotation_id: str
    supplier_org_id: str
    supplier_name: str
    reference_number: str
    version_number: int
    total_amount: float
    discount_amount: float
    tax_amount: float
    shipping_charges: float
    currency: str
    lead_time_days: int | None = None
    payment_terms: str | None = None
    warranty_terms: str | None = None
    valid_until: str | None = None
    is_shortlisted: bool
    status: str


class RfqComparisonResponse(BaseModel):
    rfq_id: str
    rfq_code: str
    quotation_count: int
    rows: list[ComparisonRow]
    summary: dict[str, Any] = Field(default_factory=dict)
