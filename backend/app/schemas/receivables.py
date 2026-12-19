"""Pydantic schemas for Phase 7 Receivables Intelligence & Evidence Passport PDFs."""

from typing import Any, Literal

from pydantic import BaseModel, Field

InvoicePaymentStatus = Literal[
    "unpaid",
    "partially_paid",
    "paid",
    "overpaid",
    "due_date_unknown",
    "overdue",
]


class PaymentRecordItem(BaseModel):
    document_id: str
    payment_reference: str | None = None
    related_invoice_number: str | None = None
    payment_date: str | None = None
    amount_paid: float
    currency: str = "INR"
    payment_method: str | None = None
    verification_status: str
    included_in_total: bool
    exclusion_reason: str | None = None


class InvoiceReceivableItem(BaseModel):
    invoice_id: str
    invoice_number: str | None = None
    chain_id: str | None = None
    chain_code: str | None = None
    buyer_id: str | None = None
    buyer_name: str | None = None
    invoice_date: str | None = None
    due_date: str | None = None
    currency: str = "INR"
    invoice_amount: float
    verified_payments_received: float
    outstanding_amount: float
    payment_status: InvoicePaymentStatus
    is_overdue: bool = False
    days_overdue: int | None = None
    last_payment_date: str | None = None
    payment_count: int = 0
    unverified_payment_count: int = 0
    duplicate_payment_count: int = 0
    explanation: str
    reconciliation_warnings: list[str] = Field(default_factory=list)


class InvoiceReceivableDetail(InvoiceReceivableItem):
    payments: list[PaymentRecordItem] = Field(default_factory=list)


class ReceivablesSummaryResponse(BaseModel):
    total_invoiced_amount: float
    total_verified_payments: float
    total_outstanding_receivables: float
    overdue_receivables: float
    partially_paid_invoices: int
    unpaid_invoices: int
    paid_invoices: int
    overpaid_invoices: int
    overdue_invoices: int
    due_date_unknown_invoices: int
    total_invoices: int


class ChainReceivablesResponse(BaseModel):
    chain_id: str
    chain_code: str
    total_invoiced: float
    total_verified_payments: float
    outstanding_amount: float
    missing_payment_evidence: bool
    invoices: list[InvoiceReceivableDetail] = Field(default_factory=list)
    payments: list[PaymentRecordItem] = Field(default_factory=list)
    reconciliation_warnings: list[str] = Field(default_factory=list)
    summary_explanation: str


class EvidencePassportResponse(BaseModel):
    id: str
    report_code: str
    chain_id: str
    chain_code: str | None = None
    file_name: str
    file_size_bytes: int = 0
    generated_by: str
    created_at: str | None = None
    download_url: str | None = None
    expires_in: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
