"""Pydantic schemas for Platform Admin Marketplace & Company Management."""

from typing import Any, Literal
from pydantic import BaseModel, Field


class AdminProductCreate(BaseModel):
    organization_id: str
    category_id: str | None = None
    sku: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = None
    industry: str | None = None
    manufacturer: str | None = None
    brand: str | None = None
    material_type: str | None = None
    specifications: dict[str, Any] = Field(default_factory=dict)
    unit: str = Field(default="unit", min_length=1, max_length=32)
    minimum_order_quantity: float = Field(default=1, ge=1)
    available_quantity: float = Field(default=100, ge=0)
    price: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=8)
    tax_rate: float = Field(default=18, ge=0, le=100)
    lead_time_days: int | None = Field(default=7, ge=0)
    purchase_method: Literal["direct_purchase", "rfq", "both"] = "both"
    status: Literal["draft", "published", "unpublished", "archived"] = "published"
    image_urls: list[str] = Field(default_factory=list)
    is_demo: bool = True


class AdminProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    category_id: str | None = None
    industry: str | None = None
    manufacturer: str | None = None
    brand: str | None = None
    material_type: str | None = None
    specifications: dict[str, Any] | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=32)
    minimum_order_quantity: float | None = Field(default=None, ge=1)
    available_quantity: float | None = Field(default=None, ge=0)
    price: float | None = Field(default=None, ge=0)
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    lead_time_days: int | None = Field(default=None, ge=0)
    purchase_method: Literal["direct_purchase", "rfq", "both"] | None = None
    status: Literal["draft", "published", "unpublished", "archived"] | None = None
    image_urls: list[str] | None = None


class AdminCompanyStatusUpdate(BaseModel):
    is_active: bool
    reason: str | None = None
