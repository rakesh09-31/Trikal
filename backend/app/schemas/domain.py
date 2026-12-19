"""Pydantic schemas for counterparties (buyers), transaction chains, and dashboard summary."""

from datetime import date
from decimal import Decimal
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-()\s]{7,20}$")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")

ChainStatus = Literal[
    "draft",
    "active",
    "awaiting_documents",
    "under_reconciliation",
    "disputed",
    "completed",
    "archived",
]


def _clean_optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _validate_email(value: str | None) -> str | None:
    cleaned = _clean_optional_str(value)
    if cleaned is not None and not EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address format.")
    return cleaned


def _validate_phone(value: str | None) -> str | None:
    cleaned = _clean_optional_str(value)
    if cleaned is not None and not PHONE_RE.match(cleaned):
        raise ValueError("Invalid phone number format.")
    return cleaned


def _validate_gstin(value: str | None) -> str | None:
    cleaned = _clean_optional_str(value)
    if cleaned is not None:
        upper = cleaned.upper()
        if not GSTIN_RE.match(upper):
            raise ValueError("Invalid GSTIN format (expected 15-character Indian GSTIN).")
        return upper
    return None


class CounterpartyCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    company_name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    gstin: str | None = Field(default=None, max_length=20)
    payment_terms_days: int = Field(default=30, ge=0, le=365)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 2:
            raise ValueError("Buyer name must be at least 2 characters.")
        return s

    @field_validator("company_name", "address")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        return _clean_optional_str(v)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str | None) -> str | None:
        return _validate_email(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("gstin")
    @classmethod
    def check_gstin(cls, v: str | None) -> str | None:
        return _validate_gstin(v)


class CounterpartyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    company_name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    gstin: str | None = Field(default=None, max_length=20)
    payment_terms_days: int | None = Field(default=None, ge=0, le=365)
    is_archived: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if len(s) < 2:
            raise ValueError("Buyer name must be at least 2 characters.")
        return s

    @field_validator("company_name", "address")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        return _clean_optional_str(v)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str | None) -> str | None:
        return _validate_email(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("gstin")
    @classmethod
    def check_gstin(cls, v: str | None) -> str | None:
        return _validate_gstin(v)


class CounterpartyResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    gstin: str | None = None
    payment_terms_days: int = 30
    is_archived: bool = False
    transaction_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class PaginatedCounterparties(BaseModel):
    items: list[CounterpartyResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ChainCreate(BaseModel):
    counterparty_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1500)
    transaction_date: date
    expected_amount: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    status: ChainStatus = "draft"

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 2:
            raise ValueError("Transaction title must be at least 2 characters.")
        return s

    @field_validator("description")
    @classmethod
    def strip_description(cls, v: str | None) -> str | None:
        return _clean_optional_str(v)

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str) -> str:
        c = v.strip().upper()
        if len(c) != 3 or not c.isalpha():
            raise ValueError("Currency must be a 3-letter ISO code (e.g. INR).")
        return c


class ChainUpdate(BaseModel):
    counterparty_id: str | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1500)
    transaction_date: date | None = None
    expected_amount: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    status: ChainStatus | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if len(s) < 2:
            raise ValueError("Transaction title must be at least 2 characters.")
        return s

    @field_validator("description")
    @classmethod
    def strip_description(cls, v: str | None) -> str | None:
        return _clean_optional_str(v)

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str | None) -> str | None:
        if v is None:
            return None
        c = v.strip().upper()
        if len(c) != 3 or not c.isalpha():
            raise ValueError("Currency must be a 3-letter ISO code (e.g. INR).")
        return c


class ChainBuyerSummary(BaseModel):
    id: str
    name: str
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    gstin: str | None = None


class ChainResponse(BaseModel):
    id: str
    organization_id: str
    chain_code: str
    counterparty_id: str | None = None
    buyer: ChainBuyerSummary | None = None
    title: str
    description: str | None = None
    transaction_date: str | None = None
    expected_amount: float | None = None
    currency: str = "INR"
    status: ChainStatus
    created_by: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class PaginatedChains(BaseModel):
    items: list[ChainResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class DashboardSummaryResponse(BaseModel):
    total_buyers: int
    total_transactions: int
    active_transactions: int
    completed_transactions: int
    attention_required_transactions: int
