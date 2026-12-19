"""Pydantic schemas for Phase E: Production Orders, BOMs, MRP, Stages, Batches, QC Handoff & Procurement."""

from typing import Literal

from pydantic import BaseModel, Field


class BomComponentInput(BaseModel):
    material_product_id: str
    quantity_per_unit: float = Field(..., gt=0)
    unit: str = Field(default="pcs", max_length=30)
    wastage_percent: float = Field(default=0, ge=0, le=100)
    specifications: str | None = Field(default=None, max_length=500)
    alternative_material_id: str | None = None


class BomCreate(BaseModel):
    product_id: str
    bom_code: str | None = Field(default=None, max_length=40)
    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=500)
    components: list[BomComponentInput] = Field(default_factory=list)


class BomVersionCreate(BaseModel):
    notes: str | None = Field(default=None, max_length=500)
    components: list[BomComponentInput] = Field(default_factory=list)


class ProductionOrderCreate(BaseModel):
    sales_order_id: str | None = None
    purchase_order_id: str | None = None
    customer_org_id: str | None = None
    product_id: str
    bom_version_id: str | None = None
    warehouse_id: str | None = None
    required_quantity: float = Field(..., gt=0)
    specifications: str | None = Field(default=None, max_length=1000)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    planned_start_date: str | None = None
    expected_completion_date: str | None = None
    production_location: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=1000)


class ProductionScheduleRequest(BaseModel):
    planned_start_date: str
    expected_completion_date: str
    production_location: str | None = None


class ProductionHoldRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=500)


class ProductionCompleteRequest(BaseModel):
    completed_quantity: float | None = Field(default=None, gt=0)
    rejected_quantity: float = Field(default=0, ge=0)
    warehouse_id: str | None = None
    note: str | None = Field(default=None, max_length=500)


class MaterialStockActionRequest(BaseModel):
    material_product_id: str
    warehouse_id: str
    quantity: float = Field(..., gt=0)
    batch_id: str | None = None
    note: str | None = Field(default=None, max_length=500)


class ProductionStageCreate(BaseModel):
    stage_name: str = Field(..., min_length=2, max_length=120)
    sequence_order: int = Field(..., ge=1)
    assigned_team: str | None = Field(default=None, max_length=120)
    planned_start: str | None = None
    planned_completion: str | None = None
    notes: str | None = Field(default=None, max_length=500)


class ProductionStageUpdate(BaseModel):
    status: Literal["pending", "in_progress", "completed", "on_hold", "skipped"] | None = None
    quantity_processed: float | None = Field(default=None, ge=0)
    quantity_rejected: float | None = Field(default=None, ge=0)
    assigned_team: str | None = None
    notes: str | None = None


class ProductionBatchCreate(BaseModel):
    production_order_id: str
    batch_number: str | None = Field(default=None, max_length=50)
    planned_quantity: float = Field(..., gt=0)
    start_date: str | None = None
    assigned_team: str | None = Field(default=None, max_length=120)


class QualityHandoffCreate(BaseModel):
    batch_id: str | None = None
    quantity_submitted: float = Field(..., gt=0)
    remarks: str | None = Field(default=None, max_length=500)


class ProcurementItemInput(BaseModel):
    product_id: str | None = None
    description: str = Field(..., min_length=2, max_length=300)
    quantity: float = Field(..., gt=0)
    unit: str = Field(default="pcs", max_length=30)
    specifications: str | None = Field(default=None, max_length=500)


class ProcurementRequestCreate(BaseModel):
    request_type: Literal["raw_material", "component", "equipment", "maintenance", "service"] = "raw_material"
    department: str | None = Field(default=None, max_length=120)
    production_order_id: str | None = None
    required_date: str | None = None
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    justification: str | None = Field(default=None, max_length=1000)
    items: list[ProcurementItemInput] = Field(default_factory=list)


class ProcurementRejectRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=500)
