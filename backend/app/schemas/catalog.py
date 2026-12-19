"""Pydantic schemas for Phase B: Product Catalog, Services, Warehouses, and Inventory."""

from typing import Any, Literal

from pydantic import BaseModel, Field

CatalogStatus = Literal["draft", "published", "unpublished", "archived"]
PricingModel = Literal["fixed", "hourly", "daily", "per_unit", "custom_quote"]


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    industry: str | None = Field(default=None, max_length=120)
    parent_id: str | None = None


class CategoryResponse(BaseModel):
    id: str
    parent_id: str | None = None
    industry: str | None = None
    name: str
    slug: str


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=3000)
    category_id: str | None = None
    industry: str | None = Field(default=None, max_length=120)
    manufacturer: str | None = Field(default=None, max_length=200)
    brand: str | None = Field(default=None, max_length=120)
    specifications: dict[str, Any] = Field(default_factory=dict)
    unit: str = Field(default="pcs", min_length=1, max_length=30)
    minimum_order_quantity: float = Field(default=1, ge=0)
    available_quantity: float = Field(default=0, ge=0)
    price: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    tax_rate: float = Field(default=0, ge=0, le=100)
    lead_time_days: int | None = Field(default=None, ge=0)
    delivery_locations: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)
    status: CatalogStatus = "draft"


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=80)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=3000)
    category_id: str | None = None
    industry: str | None = Field(default=None, max_length=120)
    manufacturer: str | None = Field(default=None, max_length=200)
    brand: str | None = Field(default=None, max_length=120)
    specifications: dict[str, Any] | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=30)
    minimum_order_quantity: float | None = Field(default=None, ge=0)
    price: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    lead_time_days: int | None = Field(default=None, ge=0)
    delivery_locations: list[str] | None = None
    image_urls: list[str] | None = None
    status: CatalogStatus | None = None


class ProductResponse(BaseModel):
    id: str
    organization_id: str
    company_name: str | None = None
    verification_status: str = "unverified"
    category_id: str | None = None
    sku: str
    name: str
    description: str | None = None
    industry: str | None = None
    manufacturer: str | None = None
    brand: str | None = None
    specifications: dict[str, Any] = Field(default_factory=dict)
    unit: str = "pcs"
    minimum_order_quantity: float = 1
    available_quantity: float = 0
    price: float | None = None
    currency: str = "INR"
    tax_rate: float = 0
    lead_time_days: int | None = None
    delivery_locations: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)
    status: CatalogStatus = "draft"
    created_at: str | None = None
    updated_at: str | None = None


class ServiceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=3000)
    service_category: str | None = Field(default=None, max_length=120)
    industry: str | None = Field(default=None, max_length=120)
    pricing_model: PricingModel = "custom_quote"
    starting_price: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    coverage_area: str | None = Field(default=None, max_length=200)
    delivery_timeline: str | None = Field(default=None, max_length=160)
    specifications: str | None = Field(default=None, max_length=2000)
    image_urls: list[str] = Field(default_factory=list)
    status: CatalogStatus = "draft"


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=3000)
    service_category: str | None = Field(default=None, max_length=120)
    industry: str | None = Field(default=None, max_length=120)
    pricing_model: PricingModel | None = None
    starting_price: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    coverage_area: str | None = Field(default=None, max_length=200)
    delivery_timeline: str | None = Field(default=None, max_length=160)
    specifications: str | None = Field(default=None, max_length=2000)
    image_urls: list[str] | None = None
    status: CatalogStatus | None = None


class ServiceResponse(BaseModel):
    id: str
    organization_id: str
    company_name: str | None = None
    name: str
    description: str | None = None
    service_category: str | None = None
    industry: str | None = None
    pricing_model: PricingModel = "custom_quote"
    starting_price: float | None = None
    currency: str = "INR"
    coverage_area: str | None = None
    delivery_timeline: str | None = None
    specifications: str | None = None
    image_urls: list[str] = Field(default_factory=list)
    status: CatalogStatus = "draft"
    created_at: str | None = None


class WarehouseCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name: str = Field(..., min_length=2, max_length=160)
    address: str | None = Field(default=None, max_length=400)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)


class WarehouseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    address: str | None = Field(default=None, max_length=400)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class WarehouseResponse(BaseModel):
    id: str
    organization_id: str
    code: str
    name: str
    address: str | None = None
    city: str | None = None
    state: str | None = None
    is_active: bool = True


class StockOpRequest(BaseModel):
    product_id: str
    warehouse_id: str
    quantity: float = Field(..., gt=0)
    reference_note: str | None = Field(default=None, max_length=400)


class StockTransferRequest(BaseModel):
    product_id: str
    source_warehouse_id: str
    target_warehouse_id: str
    quantity: float = Field(..., gt=0)
    reference_note: str | None = Field(default=None, max_length=400)


class StockAdjustRequest(BaseModel):
    product_id: str
    warehouse_id: str
    new_available_qty: float = Field(..., ge=0)
    reference_note: str = Field(..., min_length=2, max_length=400)


class InventoryBalanceResponse(BaseModel):
    id: str
    product_id: str
    product_name: str
    product_sku: str
    warehouse_id: str
    warehouse_name: str
    available_qty: float
    reserved_qty: float
    damaged_qty: float
    in_transit_qty: float
    reorder_threshold: float


class InventorySummaryResponse(BaseModel):
    total_skus: int
    total_warehouses: int
    total_available_qty: float
    total_reserved_qty: float
    total_damaged_qty: float
    low_stock_items: int


class InventoryMovementResponse(BaseModel):
    id: str
    product_id: str
    product_name: str | None = None
    warehouse_id: str
    target_warehouse_id: str | None = None
    movement_type: str
    quantity: float
    previous_available: float
    new_available: float
    reference_note: str | None = None
    actor_id: str
    created_at: str | None = None
