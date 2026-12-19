"""Service layer for Phase I: Messaging, Tasks, Approvals, Rules, Notifications & Activity."""

from datetime import date, datetime, timezone
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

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

logger = logging.getLogger("tracex.collaboration")

ADMIN_ROLES = {"owner", "admin"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today_iso() -> str:
    return date.today().isoformat()


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot modify collaboration records.")


class CollaborationService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _log_activity(self, org_id: str, event_type: str, description: str, actor_id: str, entity_type: str | None = None, entity_id: str | None = None) -> None:
        self._supabase.table("business_activity_events").insert(
            {
                "organization_id": org_id,
                "event_type": event_type,
                "description": description,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "actor_id": actor_id,
            }
        ).execute()

    def create_notification_idempotent(
        self,
        org_id: str,
        recipient_user_id: str,
        event_type: str,
        title: str,
        message: str,
        idempotency_key: str,
        entity_type: str | None = None,
        entity_id: str | None = None,
        route_path: str | None = None,
    ) -> dict[str, Any]:
        existing = (
            self._supabase.table("business_notifications")
            .select("*")
            .eq("recipient_user_id", recipient_user_id)
            .eq("idempotency_key", idempotency_key)
            .execute()
        ).data or []
        if existing:
            return existing[0]
        return (
            self._supabase.table("business_notifications")
            .insert(
                {
                    "organization_id": org_id,
                    "recipient_user_id": recipient_user_id,
                    "event_type": event_type,
                    "idempotency_key": idempotency_key,
                    "title": title,
                    "message": message,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "route_path": route_path,
                    "is_read": False,
                    "delivery_channel": "in_app",
                    "delivery_status": "delivered",
                }
            )
            .execute()
        ).data[0]

    def _can_access_conv(self, conv: dict[str, Any], org_id: str) -> bool:
        if conv.get("conversation_type") == "internal":
            return str(conv["owner_org_id"]) == org_id
        participants = {str(x) for x in (conv.get("participant_org_ids") or [])}
        return str(conv["owner_org_id"]) == org_id or org_id in participants

    # ---------- Conversations & Messages ----------
    def list_conversations(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("business_conversations").select("*").execute()).data or []
        mine = [r for r in rows if self._can_access_conv(r, org_id)]
        mine.sort(key=lambda r: str(r.get("last_message_at") or r.get("created_at") or ""), reverse=True)
        return mine

    def create_conversation(self, org_id: str, actor_id: str, role: str, payload: ConversationCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        p_orgs = [] if payload.conversation_type == "internal" else list(dict.fromkeys([org_id, *payload.participant_org_ids]))
        conv = (
            self._supabase.table("business_conversations")
            .insert(
                {
                    "conversation_type": payload.conversation_type,
                    "title": payload.title.strip(),
                    "owner_org_id": org_id,
                    "participant_org_ids": p_orgs,
                    "entity_type": payload.entity_type,
                    "entity_id": payload.entity_id,
                    "status": "active",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        self._supabase.table("business_conversation_members").insert(
            {"conversation_id": str(conv["id"]), "organization_id": org_id, "user_id": actor_id, "role": "owner"}
        ).execute()
        self._log_activity(org_id, "conversation.created", f"Started conversation: {conv['title']}", actor_id, "conversation", str(conv["id"]))
        return conv

    def get_conversation(self, org_id: str, conv_id: str) -> dict[str, Any]:
        res = self._supabase.table("business_conversations").select("*").eq("id", conv_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        conv = res.data[0]
        if not self._can_access_conv(conv, org_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        return conv

    def list_messages(self, org_id: str, conv_id: str) -> list[dict[str, Any]]:
        self.get_conversation(org_id, conv_id)
        rows = (self._supabase.table("business_messages").select("*").eq("conversation_id", conv_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""))
        return rows

    def send_message(self, org_id: str, actor_id: str, role: str, conv_id: str, payload: MessageCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        self.get_conversation(org_id, conv_id)
        now = _now_iso()
        msg = (
            self._supabase.table("business_messages")
            .insert(
                {
                    "conversation_id": conv_id,
                    "sender_org_id": org_id,
                    "sender_id": actor_id,
                    "body": payload.body.strip(),
                    "reply_to_id": payload.reply_to_id,
                    "attachment_document_id": payload.attachment_document_id,
                    "is_edited": False,
                    "is_deleted": False,
                }
            )
            .execute()
        ).data[0]
        self._supabase.table("business_conversations").update({"last_message_at": now}).eq("id", conv_id).execute()
        return msg

    def edit_message(self, org_id: str, actor_id: str, message_id: str, payload: MessageUpdate) -> dict[str, Any]:
        res = self._supabase.table("business_messages").select("*").eq("id", message_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found.")
        msg = res.data[0]
        if str(msg["sender_id"]) != actor_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own messages.")
        return (
            self._supabase.table("business_messages")
            .update({"body": payload.body.strip(), "is_edited": True})
            .eq("id", message_id)
            .execute()
        ).data[0]

    def mark_message_read(self, actor_id: str, message_id: str) -> dict[str, Any]:
        existing = (
            self._supabase.table("business_message_reads")
            .select("*")
            .eq("message_id", message_id)
            .eq("user_id", actor_id)
            .execute()
        ).data or []
        if existing:
            return existing[0]
        return (
            self._supabase.table("business_message_reads")
            .insert({"message_id": message_id, "user_id": actor_id})
            .execute()
        ).data[0]

    def search_messages(self, org_id: str, query: str) -> list[dict[str, Any]]:
        conv_ids = {str(c["id"]) for c in self.list_conversations(org_id)}
        q = query.strip().lower()
        rows = (self._supabase.table("business_messages").select("*").execute()).data or []
        return [r for r in rows if str(r["conversation_id"]) in conv_ids and q in str(r.get("body") or "").lower()]

    # ---------- Tasks ----------
    def list_tasks(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("business_tasks").select("*").eq("organization_id", org_id).execute()).data or []
        today = _today_iso()
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return [
            {
                **r,
                "is_overdue": bool(
                    r.get("due_date") and str(r["due_date"]) < today and r.get("status") not in {"completed", "cancelled"}
                ),
            }
            for r in rows
        ]

    def create_task(self, org_id: str, actor_id: str, role: str, payload: TaskCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        existing = (self._supabase.table("business_tasks").select("id").eq("organization_id", org_id).execute()).data or []
        ref = f"TSK-{len(existing) + 1:04d}"
        task = (
            self._supabase.table("business_tasks")
            .insert(
                {
                    "task_reference": ref,
                    "organization_id": org_id,
                    "title": payload.title.strip(),
                    "description": payload.description,
                    "category": payload.category,
                    "priority": payload.priority,
                    "status": "assigned" if payload.assigned_user_id else "open",
                    "assigned_user_id": payload.assigned_user_id,
                    "created_by": actor_id,
                    "entity_type": payload.entity_type,
                    "entity_id": payload.entity_id,
                    "due_date": payload.due_date,
                }
            )
            .execute()
        ).data[0]
        if payload.assigned_user_id:
            self.create_notification_idempotent(
                org_id,
                payload.assigned_user_id,
                "task_assigned",
                f"Task assigned: {ref}",
                payload.title.strip(),
                f"task_assigned:{task['id']}:{payload.assigned_user_id}",
                "task",
                str(task["id"]),
                "/tasks",
            )
        self._log_activity(org_id, "task.created", f"Created task {ref}: {payload.title}", actor_id, "task", str(task["id"]))
        return task

    def update_task(self, org_id: str, actor_id: str, role: str, task_id: str, payload: TaskUpdate) -> dict[str, Any]:
        _check_not_viewer(role)
        res = self._supabase.table("business_tasks").select("*").eq("id", task_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
        updates = {k: v for k, v in payload.model_dump().items() if v is not None}
        if updates.get("status") == "completed":
            updates["completed_at"] = _now_iso()
        return (self._supabase.table("business_tasks").update(updates).eq("id", task_id).execute()).data[0]

    def add_task_comment(self, org_id: str, actor_id: str, role: str, task_id: str, payload: TaskCommentCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        res = self._supabase.table("business_tasks").select("id").eq("id", task_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
        return (
            self._supabase.table("business_task_comments")
            .insert({"task_id": task_id, "organization_id": org_id, "author_id": actor_id, "body": payload.body.strip()})
            .execute()
        ).data[0]

    # ---------- Approval Rules & Requests ----------
    def list_approval_rules(self, org_id: str) -> list[dict[str, Any]]:
        return (self._supabase.table("business_approval_rules").select("*").eq("organization_id", org_id).execute()).data or []

    def create_approval_rule(self, org_id: str, actor_id: str, role: str, payload: ApprovalRuleCreate) -> dict[str, Any]:
        if role not in ADMIN_ROLES:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins or owners can manage approval rules.")
        return (
            self._supabase.table("business_approval_rules")
            .insert(
                {
                    "organization_id": org_id,
                    "name": payload.name.strip(),
                    "approval_type": payload.approval_type,
                    "min_amount": payload.min_amount,
                    "required_role": payload.required_role,
                    "steps_required": payload.steps_required,
                    "is_active": True,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def list_approvals(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("business_approval_requests").select("*").eq("organization_id", org_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows

    def create_approval(self, org_id: str, actor_id: str, role: str, payload: ApprovalRequestCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        # Match organization-specific approval rule by type & threshold
        rules = [
            r
            for r in self.list_approval_rules(org_id)
            if r.get("is_active")
            and r.get("approval_type") == payload.approval_type
            and float(payload.amount or 0) >= float(r.get("min_amount") or 0)
        ]
        matched = sorted(rules, key=lambda r: float(r.get("min_amount") or 0), reverse=True)[0] if rules else None
        req_role = payload.required_role or (str(matched["required_role"]) if matched else "owner")
        total_steps = int(matched["steps_required"]) if matched else 1

        existing = (self._supabase.table("business_approval_requests").select("id").eq("organization_id", org_id).execute()).data or []
        ref = f"APR-{len(existing) + 1:04d}"
        req = (
            self._supabase.table("business_approval_requests")
            .insert(
                {
                    "approval_reference": ref,
                    "organization_id": org_id,
                    "approval_type": payload.approval_type,
                    "entity_type": payload.entity_type,
                    "entity_id": payload.entity_id,
                    "title": payload.title.strip(),
                    "description": payload.description,
                    "amount": payload.amount,
                    "required_role": req_role,
                    "current_step": 1,
                    "total_steps": total_steps,
                    "priority": payload.priority,
                    "status": "pending",
                    "requested_by": actor_id,
                    "assigned_approver_id": payload.assigned_approver_id,
                    "due_date": payload.due_date,
                }
            )
            .execute()
        ).data[0]
        if payload.assigned_approver_id:
            self.create_notification_idempotent(
                org_id,
                payload.assigned_approver_id,
                "approval_requested",
                f"Approval requested: {ref}",
                payload.title.strip(),
                f"approval_req:{req['id']}:{payload.assigned_approver_id}",
                "approval",
                str(req["id"]),
                "/approvals",
            )
        self._log_activity(org_id, "approval.requested", f"Requested approval {ref}: {payload.title}", actor_id, "approval", str(req["id"]))
        return req

    def decide_approval(
        self, org_id: str, actor_id: str, role: str, approval_id: str, decision: str, payload: ApprovalDecisionRequest
    ) -> dict[str, Any]:
        res = (
            self._supabase.table("business_approval_requests")
            .select("*")
            .eq("id", approval_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
        req = res.data[0]
        if req["status"] != "pending":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Approval request is no longer pending.")
        # Separation of duties: requester cannot approve own request
        if decision == "approved" and str(req["requested_by"]) == actor_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Requesters cannot approve their own request.")
        if decision in {"rejected", "returned"} and not (payload.notes or "").strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A reason/note is required when rejecting or returning.")
        if role not in {str(req["required_role"]), "owner", "admin"}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Requires role '{req['required_role']}' or admin/owner.")

        cur_step = int(req.get("current_step") or 1)
        tot_steps = int(req.get("total_steps") or 1)
        self._supabase.table("business_approval_decisions").insert(
            {
                "approval_id": approval_id,
                "organization_id": org_id,
                "step_number": cur_step,
                "actor_id": actor_id,
                "decision": decision,
                "notes": payload.notes,
            }
        ).execute()

        if decision == "approved" and cur_step < tot_steps:
            upd_data: dict[str, Any] = {"current_step": cur_step + 1, "status": "pending"}
        else:
            upd_data = {"status": decision, "decision_notes": payload.notes}

        upd = (self._supabase.table("business_approval_requests").update(upd_data).eq("id", approval_id).execute()).data[0]
        self._log_activity(org_id, f"approval.{decision}", f"{req['approval_reference']} {decision}", actor_id, "approval", approval_id)
        return upd

    # ---------- Notifications & Activity ----------
    def list_notifications(self, actor_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("business_notifications").select("*").eq("recipient_user_id", actor_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows

    def unread_count(self, actor_id: str) -> dict[str, int]:
        rows = self.list_notifications(actor_id)
        return {"unread_count": sum(1 for r in rows if not r.get("is_read"))}

    def mark_notification_read(self, actor_id: str, notif_id: str) -> dict[str, Any]:
        res = (
            self._supabase.table("business_notifications")
            .select("*")
            .eq("id", notif_id)
            .eq("recipient_user_id", actor_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
        return (self._supabase.table("business_notifications").update({"is_read": True}).eq("id", notif_id).execute()).data[0]

    def mark_all_notifications_read(self, actor_id: str) -> dict[str, int]:
        rows = self.list_notifications(actor_id)
        cnt = 0
        for r in rows:
            if not r.get("is_read"):
                self._supabase.table("business_notifications").update({"is_read": True}).eq("id", str(r["id"])).execute()
                cnt += 1
        return {"updated": cnt}

    def get_preferences(self, actor_id: str) -> dict[str, Any]:
        res = self._supabase.table("business_notification_preferences").select("*").eq("user_id", actor_id).execute()
        if res.data:
            return res.data[0]
        return {"user_id": actor_id, "in_app_enabled": True, "email_enabled": False, "whatsapp_enabled": False}

    def update_preferences(self, actor_id: str, payload: NotificationPreferencesUpdate) -> dict[str, Any]:
        existing = self._supabase.table("business_notification_preferences").select("*").eq("user_id", actor_id).execute().data or []
        updates = {k: v for k, v in payload.model_dump().items() if v is not None}
        if existing:
            return (self._supabase.table("business_notification_preferences").update(updates).eq("user_id", actor_id).execute()).data[0]
        return (
            self._supabase.table("business_notification_preferences")
            .insert({"user_id": actor_id, "in_app_enabled": True, "email_enabled": False, "whatsapp_enabled": False, **updates})
            .execute()
        ).data[0]

    def list_activity(self, org_id: str) -> list[dict[str, Any]]:
        rows = (self._supabase.table("business_activity_events").select("*").eq("organization_id", org_id).execute()).data or []
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return rows
