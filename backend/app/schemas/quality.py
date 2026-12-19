"""Pydantic schemas for Phase G: Quality Plans, Inspections, NCRs, Quarantine, CAPA & Disputes."""

from typing import Literal

from pydantic import BaseModel, Field

INSPECTION_TYPES = Literal[
    "incoming_material",
    "in_process",
    "final_product",
    "pre_dispatch",
    "goods_receipt",
    "supplier_quality",
    "customer_return",
]


class PlanCriterionInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    measurement_type: Literal["numeric", "text", "boolean", "pass_fail", "image", "document"] = "numeric"
    expected_value: str | None = None
    lower_tolerance: float | None = None
    upper_tolerance: float | None = None
    unit: str | None = None
    is_mandatory: bool = True
    instructions: str | None = None


class QualityPlanCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    plan_code: str | None = Field(default=None, max_length=40)
    description: str | None = None
    product_id: str | None = None
    industry: str | None = None
    inspection_stage: INSPECTION_TYPES = "final_product"
    sampling_instructions: str | None = None
    acceptance_rules: str | None = None
    criteria: list[PlanCriterionInput] = Field(default_factory=list)


class QualityPlanVersionCreate(BaseModel):
    sampling_instructions: str | None = None
    acceptance_rules: str | None = None
    criteria: list[PlanCriterionInput] = Field(default_factory=list)


class MeasurementInput(BaseModel):
    criterion_id: str | None = None
    criterion_name: str = Field(..., min_length=1, max_length=200)
    measurement_type: Literal["numeric", "text", "boolean", "pass_fail", "image", "document"] = "numeric"
    expected_value: str | None = None
    actual_value: str | None = None
    numeric_value: float | None = None
    lower_tolerance: float | None = None
    upper_tolerance: float | None = None
    unit: str | None = None
    is_mandatory: bool = False
    result: Literal["pending", "pass", "fail", "conditional"] | None = None
    notes: str | None = None


class InspectionCreate(BaseModel):
    inspection_type: INSPECTION_TYPES = "final_product"
    plan_version_id: str | None = None
    product_id: str | None = None
    supplier_org_id: str | None = None
    purchase_order_id: str | None = None
    production_order_id: str | None = None
    batch_id: str | None = None
    shipment_id: str | None = None
    goods_receipt_id: str | None = None
    notes: str | None = None
    measurements: list[MeasurementInput] = Field(default_factory=list)


class InspectionDecisionRequest(BaseModel):
    decision: Literal["passed", "conditional", "failed"] = "passed"
    reason: str | None = Field(default=None, max_length=1000)


class NcrCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=250)
    description: str | None = None
    defect_category: str | None = None
    severity: Literal["critical", "major", "minor"] = "major"
    detection_stage: str | None = None
    inspection_id: str | None = None
    product_id: str | None = None
    batch_id: str | None = None
    purchase_order_id: str | None = None
    shipment_id: str | None = None
    goods_receipt_id: str | None = None
    affected_quantity: float = Field(default=0, ge=0)
    responsible_org_id: str | None = None


class NcrUpdate(BaseModel):
    root_cause: str | None = None
    containment_action: str | None = None
    corrective_action: str | None = None
    preventive_action: str | None = None
    resolution_notes: str | None = None
    status: Literal[
        "open",
        "under_investigation",
        "containment_in_progress",
        "corrective_action_required",
        "awaiting_verification",
        "resolved",
    ] | None = None


class NcrAssignRequest(BaseModel):
    assigned_owner_id: str


class QuarantineCreate(BaseModel):
    product_id: str
    warehouse_id: str
    batch_id: str | None = None
    inspection_id: str | None = None
    ncr_id: str | None = None
    quantity: float = Field(..., gt=0)
    reason: str = Field(..., min_length=3, max_length=500)


class QuarantineActionRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class CapaCreate(BaseModel):
    ncr_id: str | None = None
    capa_type: Literal["corrective", "preventive"] = "corrective"
    problem_description: str = Field(..., min_length=3, max_length=1000)
    root_cause_category: str | None = None
    root_cause_analysis: str | None = None
    action_plan: str | None = None
    assigned_owner_id: str | None = None
    due_date: str | None = None
    priority: Literal["low", "normal", "high", "urgent"] = "normal"


class CapaVerifyRequest(BaseModel):
    effective: bool
    notes: str | None = Field(default=None, max_length=1000)


class DisputeCreate(BaseModel):
    buyer_org_id: str
    supplier_org_id: str
    purchase_order_id: str | None = None
    shipment_id: str | None = None
    goods_receipt_id: str | None = None
    inspection_id: str | None = None
    ncr_id: str | None = None
    category: Literal[
        "product_quality",
        "quantity_mismatch",
        "damaged_goods",
        "incorrect_specifications",
        "delivery_issues",
        "pricing_disagreement",
        "documentation_issues",
        "packaging_issues",
        "other",
    ] = "product_quality"
    description: str = Field(..., min_length=3, max_length=2000)
    disputed_quantity: float | None = Field(default=None, ge=0)
    disputed_amount: float | None = Field(default=None, ge=0)


class DisputeResponseCreate(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    evidence_document_id: str | None = None


class DisputeProposalCreate(BaseModel):
    resolution_type: Literal[
        "replacement",
        "rework",
        "return_of_goods",
        "credit_note",
        "partial_acceptance",
        "price_adjustment",
        "refund",
        "no_further_action",
        "other",
    ]
    details: str = Field(..., min_length=3, max_length=2000)


class DisputeResolveRequest(BaseModel):
    resolution_type: str = Field(..., min_length=2, max_length=80)
    final_resolution: str = Field(..., min_length=3, max_length=2000)
