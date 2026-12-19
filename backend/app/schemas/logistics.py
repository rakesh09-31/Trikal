"""Pydantic schemas for Phase F: Dispatches, Shipments, Tracking, Delivery, POD & Goods Receipts."""

from typing import Literal

from pydantic import BaseModel, Field


class DispatchItemInput(BaseModel):
    product_id: str | None = None
    order_item_id: str | None = None
    description: str = Field(..., min_length=1, max_length=300)
    quantity: float = Field(..., gt=0)
    unit: str = Field(default="pcs", max_length=30)


class DispatchCreate(BaseModel):
    purchase_order_id: str
    sales_order_id: str | None = None
    production_order_id: str | None = None
    warehouse_id: str | None = None
    dispatch_date: str | None = None
    expected_delivery_date: str | None = None
    packaging_details: str | None = None
    weight_kg: float | None = Field(default=None, ge=0)
    dimensions: str | None = None
    notes: str | None = None
    items: list[DispatchItemInput] = Field(..., min_length=1)


class ShipmentCreate(BaseModel):
    dispatch_id: str
    transport_mode: Literal["road", "rail", "air", "sea", "courier", "other"] = "road"
    vehicle_number: str | None = Field(default=None, max_length=60)
    tracking_number: str | None = Field(default=None, max_length=120)
    origin: str | None = Field(default=None, max_length=200)
    destination: str | None = Field(default=None, max_length=200)
    pickup_date: str | None = None
    estimated_delivery_date: str | None = None
    weight_kg: float | None = Field(default=None, ge=0)
    package_count: int | None = Field(default=None, ge=0)
    shipping_charges: float = Field(default=0, ge=0)


class ShipmentAssignRequest(BaseModel):
    carrier_org_id: str


class ShipmentRejectRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class ShipmentEventCreate(BaseModel):
    event_type: str = Field(..., min_length=2, max_length=80)
    description: str = Field(..., min_length=2, max_length=1000)
    event_source: Literal["manual", "carrier_api", "logistics_provider", "system"] = "manual"
    location_label: str | None = Field(default=None, max_length=200)
    supporting_document_id: str | None = None


class ShipmentLocationCreate(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy_meters: float | None = Field(default=None, ge=0)
    source: Literal["manual", "carrier_api", "logistics_provider", "gps_device"] = "manual"
    tracking_provider: str | None = Field(default=None, max_length=120)


class DeliveryAttemptCreate(BaseModel):
    outcome: Literal["attempted", "delivered", "partial", "failed", "rescheduled", "returned"]
    reason: str | None = Field(default=None, max_length=500)
    location_label: str | None = None
    remarks: str | None = None


class DeliveryCompleteRequest(BaseModel):
    delivery_location: str | None = None
    delivered_quantity: float = Field(..., gt=0)
    receiver_name: str | None = None
    receiver_designation: str | None = None
    delivery_condition: str = "good"
    remarks: str | None = None
    is_partial: bool = False


class ProofOfDeliveryCreate(BaseModel):
    document_id: str | None = None
    doc_type: Literal["delivery_receipt", "delivery_challan", "receiver_acknowledgement", "photo", "transport_doc", "other"] = "delivery_receipt"
    storage_path: str | None = None
    filename: str = Field(..., min_length=1, max_length=255)


class GoodsReceiptItemInput(BaseModel):
    product_id: str | None = None
    description: str = Field(..., min_length=1, max_length=300)
    received_qty: float = Field(default=0, ge=0)
    damaged_qty: float = Field(default=0, ge=0)
    missing_qty: float = Field(default=0, ge=0)
    excess_qty: float = Field(default=0, ge=0)


class GoodsReceiptCreate(BaseModel):
    shipment_id: str
    warehouse_id: str | None = None
    receipt_date: str | None = None
    inspection_remarks: str | None = None
    items: list[GoodsReceiptItemInput] = Field(..., min_length=1)
