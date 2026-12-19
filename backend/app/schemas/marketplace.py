"""Pydantic schemas for the Industrial B2B Marketplace & E-Commerce Module."""

from pydantic import BaseModel, Field


class CartItemAdd(BaseModel):
    product_id: str
    quantity: float = Field(..., gt=0)


class CartItemUpdate(BaseModel):
    quantity: float = Field(..., gt=0)


class DeliveryAddressCreate(BaseModel):
    label: str = Field(default="Primary Facility", min_length=2, max_length=100)
    recipient_name: str = Field(..., min_length=2, max_length=200)
    contact_person: str | None = Field(default=None, max_length=120)
    phone: str = Field(..., min_length=6, max_length=30)
    alt_phone: str | None = Field(default=None, max_length=30)
    building_name: str | None = Field(default=None, max_length=200)
    street_address: str = Field(..., min_length=3, max_length=300)
    city: str = Field(..., min_length=2, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    pin_code: str = Field(..., min_length=3, max_length=20)
    country: str = Field(default="India", max_length=80)
    instructions: str | None = Field(default=None, max_length=500)
    is_default: bool = False


class CheckoutRequest(BaseModel):
    delivery_address_id: str
    requested_delivery_date: str | None = None
    notes: str | None = Field(default=None, max_length=1000)


class MarketplaceRfqCreate(BaseModel):
    product_id: str
    quantity: float = Field(..., gt=0)
    specifications: str | None = Field(default=None, max_length=1000)
    required_delivery_date: str | None = None
    delivery_location: str | None = Field(default=None, max_length=250)
    additional_notes: str | None = Field(default=None, max_length=1000)
