"""Phase I FastAPI routes: Conversations, Messages, Tasks, Approvals, Rules, Notifications & Activity."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.collaboration import (
    ApprovalDecisionRequest,
    ApprovalRequestCreate,
    ApprovalRuleCreate,
    ConversationCreate,
    MessageCreate,
    MessageUpdate,
    NotificationPreferencesUpdate,
    TaskCommentCreate,
    TaskCreate,
    TaskUpdate,
)
from app.services.collaboration import CollaborationService

router = APIRouter(tags=["collaboration"])


# ---------- Conversations & Messages ----------
@router.get("/collaboration/conversations")
def list_conversations(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).list_conversations(membership.organization_id)


@router.post("/collaboration/conversations", status_code=201)
def create_conversation(
    payload: ConversationCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).create_conversation(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/collaboration/conversations/{conv_id}")
def get_conversation(
    conv_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).get_conversation(membership.organization_id, conv_id)


@router.get("/collaboration/conversations/{conv_id}/messages")
def list_messages(
    conv_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).list_messages(membership.organization_id, conv_id)


@router.post("/collaboration/conversations/{conv_id}/messages", status_code=201)
def send_message(
    conv_id: str,
    payload: MessageCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).send_message(membership.organization_id, user.user_id, membership.role, conv_id, payload)


@router.patch("/collaboration/messages/{message_id}")
def edit_message(
    message_id: str,
    payload: MessageUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).edit_message(membership.organization_id, user.user_id, message_id, payload)


@router.post("/collaboration/messages/{message_id}/read")
def mark_message_read(
    message_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).mark_message_read(user.user_id, message_id)


@router.get("/collaboration/messages/search")
def search_messages(
    q: str = Query(..., min_length=1),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).search_messages(membership.organization_id, q)


# ---------- Tasks ----------
@router.get("/collaboration/tasks")
def list_tasks(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).list_tasks(membership.organization_id)


@router.post("/collaboration/tasks", status_code=201)
def create_task(
    payload: TaskCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).create_task(membership.organization_id, user.user_id, membership.role, payload)


@router.patch("/collaboration/tasks/{task_id}")
def update_task(
    task_id: str,
    payload: TaskUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).update_task(membership.organization_id, user.user_id, membership.role, task_id, payload)


@router.post("/collaboration/tasks/{task_id}/comments", status_code=201)
def add_task_comment(
    task_id: str,
    payload: TaskCommentCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).add_task_comment(membership.organization_id, user.user_id, membership.role, task_id, payload)


# ---------- Approval Rules & Requests ----------
@router.get("/collaboration/approval-rules")
def list_approval_rules(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).list_approval_rules(membership.organization_id)


@router.post("/collaboration/approval-rules", status_code=201)
def create_approval_rule(
    payload: ApprovalRuleCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).create_approval_rule(membership.organization_id, user.user_id, membership.role, payload)


@router.get("/collaboration/approvals")
def list_approvals(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).list_approvals(membership.organization_id)


@router.post("/collaboration/approvals", status_code=201)
def create_approval(
    payload: ApprovalRequestCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).create_approval(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/collaboration/approvals/{approval_id}/approve")
def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).decide_approval(membership.organization_id, user.user_id, membership.role, approval_id, "approved", payload)


@router.post("/collaboration/approvals/{approval_id}/reject")
def reject_request(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).decide_approval(membership.organization_id, user.user_id, membership.role, approval_id, "rejected", payload)


@router.post("/collaboration/approvals/{approval_id}/return")
def return_request(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).decide_approval(membership.organization_id, user.user_id, membership.role, approval_id, "returned", payload)


# ---------- Notifications & Activity ----------
@router.get("/collaboration/notifications")
def list_notifications(
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).list_notifications(user.user_id)


@router.get("/collaboration/notifications/unread-count")
def unread_count(
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).unread_count(user.user_id)


@router.post("/collaboration/notifications/{notif_id}/read")
def mark_notif_read(
    notif_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).mark_notification_read(user.user_id, notif_id)


@router.post("/collaboration/notifications/read-all")
def mark_all_read(
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).mark_all_notifications_read(user.user_id)


@router.get("/collaboration/notification-preferences")
def get_prefs(
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).get_preferences(user.user_id)


@router.patch("/collaboration/notification-preferences")
def update_prefs(
    payload: NotificationPreferencesUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CollaborationService(supabase).update_preferences(user.user_id, payload)


@router.get("/collaboration/activity")
def list_activity(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return CollaborationService(supabase).list_activity(membership.organization_id)
