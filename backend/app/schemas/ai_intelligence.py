"""Pydantic schemas for Phase J: AI Business Assistant, BI Analytics, Risk Engine & Reports."""

from typing import Literal

from pydantic import BaseModel, Field


class AiConversationCreate(BaseModel):
    title: str = Field(default="Business Assistant Chat", min_length=2, max_length=200)


class AiAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    currency: str = Field(default="INR", min_length=3, max_length=10)


class RiskActionRequest(BaseModel):
    action: Literal["acknowledge", "dismiss", "resolve"]
    reason: str | None = Field(default=None, max_length=500)


class AiReportCreateRequest(BaseModel):
    report_type: Literal[
        "daily_summary",
        "weekly_operations",
        "monthly_performance",
        "financial_summary",
        "quality_report",
        "logistics_report",
        "inventory_report",
    ] = "monthly_performance"
    period_label: str = Field(default="Current Month", max_length=80)
    currency: str = Field(default="INR", min_length=3, max_length=10)
