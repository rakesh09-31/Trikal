"""Pydantic schemas for Phase D: Purchase Orders, Sales Orders, Amendments & Timeline."""

from typing import Any

from pydantic import BaseModel, Field


class OrderRejectRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)


class OrderAcceptRequest(BaseModel):
    confirmed_delivery_date: str | None = None
    supplier_remarks: str | None = Field(default=None, max_length=1000)


class OrderCancelRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=1000)


class OrderAmendmentCreate(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)
    proposed_changes: dict[str, Any] = Field(default_factory=dict)


class OrderAmendmentRespond(BaseModel):
    note: str | None = Field(default=None, max_length=1000)
