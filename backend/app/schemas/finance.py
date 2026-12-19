"""Pydantic schemas for Phase H: Invoicing, GST, AR/AP, Payments, Allocations, Adjustments & Holds."""

from typing import Literal

from pydantic import BaseModel, Field


class InvoiceItemInput(BaseModel):
    product_id: str | None = None
    description: str = Field(..., min_length=1, max_length=300)
    hsn_sac_code: str | None = None
    quantity: float = Field(..., gt=0)
    unit: str = Field(default="pcs", max_length=30)
    unit_price: float = Field(..., ge=0)
    discount_amount: float = Field(default=0, ge=0)
    tax_rate: float = Field(default=0, ge=0, le=100)


class InvoiceCreate(BaseModel):
    invoice_number: str | None = Field(default=None, max_length=60)
    invoice_type: Literal["supplier_invoice", "customer_invoice", "tax_invoice", "proforma", "credit_note", "debit_note"] = "tax_invoice"
    buyer_org_id: str
    purchase_order_id: str | None = None
    sales_order_id: str | None = None
    shipment_id: str | None = None
    goods_receipt_id: str | None = None
    invoice_date: str | None = None
    due_date: str | None = None
    currency: str = Field(default="INR", min_length=3, max_length=10)
    supplier_gstin: str | None = None
    buyer_gstin: str | None = None
    place_of_supply: str | None = None
    is_interstate: bool = False
    cess_amount: float = Field(default=0, ge=0)
    shipping_charges: float = Field(default=0, ge=0)
    other_charges: float = Field(default=0, ge=0)
    payment_terms: str | None = None
    notes: str | None = None
    items: list[InvoiceItemInput] = Field(..., min_length=1)


class InvoiceFromOrderRequest(BaseModel):
    purchase_order_id: str
    invoice_number: str | None = None
    due_date: str | None = None
    is_interstate: bool = False


class PaymentCreate(BaseModel):
    invoice_id: str | None = None
    seller_org_id: str
    payment_date: str | None = None
    amount: float = Field(..., gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    payment_method: Literal["bank_transfer", "upi", "neft", "rtgs", "imps", "cheque", "cash", "card", "payment_gateway", "other"] = "bank_transfer"
    transaction_reference: str | None = None
    utr_number: str | None = None
    notes: str | None = None


class PaymentAllocateRequest(BaseModel):
    invoice_id: str
    amount: float = Field(..., gt=0)


class AdjustmentNoteCreate(BaseModel):
    note_type: Literal["credit_note", "debit_note"]
    invoice_id: str
    dispute_id: str | None = None
    reason: str = Field(..., min_length=3, max_length=1000)
    amount: float = Field(..., gt=0)
    tax_adjustment: float = Field(default=0, ge=0)


class PaymentHoldCreate(BaseModel):
    dispute_id: str | None = None
    disputed_amount: float = Field(..., ge=0)
    reason: str = Field(..., min_length=3, max_length=1000)


class ReminderCreate(BaseModel):
    invoice_id: str
    channel: Literal["in_app", "email", "whatsapp"] = "in_app"
    reminder_date: str | None = None
    message: str | None = None


class CollectionActivityCreate(BaseModel):
    invoice_id: str
    note: str = Field(..., min_length=2, max_length=1000)
    next_follow_up_date: str | None = None
