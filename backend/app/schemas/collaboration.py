"""Pydantic schemas for Phase I: Conversations, Messages, Tasks, Approvals, Notifications & Activity."""

from typing import Literal

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    conversation_type: Literal["direct", "transaction", "internal", "group", "support"] = "transaction"
    title: str = Field(..., min_length=2, max_length=200)
    participant_org_ids: list[str] = Field(default_factory=list)
    entity_type: str | None = None
    entity_id: str | None = None


class MessageCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    reply_to_id: str | None = None
    attachment_document_id: str | None = None


class MessageUpdate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = None
    category: Literal["procurement", "production", "logistics", "quality", "finance", "documentation", "follow_up", "general"] = "general"
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    assigned_user_id: str | None = None
    entity_type: str | None = None
    entity_id: str | None = None
    due_date: str | None = None


class TaskUpdate(BaseModel):
    status: Literal["open", "assigned", "in_progress", "blocked", "under_review", "completed", "cancelled"] | None = None
    priority: Literal["low", "normal", "high", "urgent"] | None = None
    description: str | None = None
    due_date: str | None = None


class TaskCommentCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)


class ApprovalRuleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    approval_type: str = Field(..., min_length=2, max_length=80)
    min_amount: float = Field(default=0, ge=0)
    required_role: str = Field(default="finance_manager", min_length=2, max_length=60)
    steps_required: int = Field(default=1, ge=1, le=5)


class ApprovalRequestCreate(BaseModel):
    approval_type: str = Field(..., min_length=2, max_length=80)
    entity_type: str | None = None
    entity_id: str | None = None
    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = None
    amount: float | None = Field(default=None, ge=0)
    required_role: str | None = None
    assigned_approver_id: str | None = None
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    due_date: str | None = None


class ApprovalDecisionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)


class NotificationPreferencesUpdate(BaseModel):
    in_app_enabled: bool | None = None
    email_enabled: bool | None = None
    whatsapp_enabled: bool | None = None
