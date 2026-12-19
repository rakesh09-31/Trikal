"""Phase I tests: Conversations, Messaging, Tasks, Multi-step Approvals, Rules, Notifications & Activity."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-i"


class _R:
    def __init__(self, data: Any) -> None:
        self.data = data


class _Q:
    def __init__(self, db: dict[str, list[dict[str, Any]]], table: str) -> None:
        self._db = db
        self._table = table
        self._op = "select"
        self._filters: list[tuple[str, Any]] = []
        self._payload: dict[str, Any] | None = None

    def select(self, *_a: Any) -> "_Q":
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> "_Q":
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload: dict[str, Any]) -> "_Q":
        self._op = "update"
        self._payload = payload
        return self

    def eq(self, col: str, val: Any) -> "_Q":
        self._filters.append((col, val))
        return self

    def execute(self) -> _R:
        rows = self._db.setdefault(self._table, [])
        now = datetime.now(timezone.utc).isoformat()
        if self._op == "insert" and self._payload is not None:
            rec = dict(self._payload)
            rec.setdefault("id", str(uuid.uuid4()))
            rec.setdefault("created_at", now)
            rec.setdefault("updated_at", now)
            rows.append(rec)
            return _R([rec])
        if self._op == "update" and self._payload is not None:
            upd = []
            for r in rows:
                if all(r.get(k) == v for k, v in self._filters):
                    r.update(self._payload)
                    r["updated_at"] = now
                    upd.append(dict(r))
            return _R(upd)
        matched = [dict(r) for r in rows if all(r.get(k) == v for k, v in self._filters)]
        if self._table == "organization_members":
            orgs = {o["id"]: o for o in self._db.get("organizations", [])}
            for m in matched:
                m["organizations"] = orgs.get(m["organization_id"])
        return _R(matched)


class _DB:
    def __init__(self) -> None:
        self.db: dict[str, list[dict[str, Any]]] = {
            "organizations": [],
            "organization_members": [],
            "business_conversations": [],
            "business_conversation_members": [],
            "business_messages": [],
            "business_message_reads": [],
            "business_tasks": [],
            "business_task_comments": [],
            "business_approval_rules": [],
            "business_approval_requests": [],
            "business_approval_decisions": [],
            "business_notifications": [],
            "business_notification_preferences": [],
            "business_activity_events": [],
        }

    def table(self, name: str) -> _Q:
        return _Q(self.db, name)


def _token(uid: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": uid, "email": email, "aud": "authenticated", "iat": now, "exp": now + timedelta(hours=1)},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def _client(db: _DB) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-anon",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )
    app.dependency_overrides[get_supabase_admin] = lambda: db
    return TestClient(app)


def test_phase_i_messaging_tasks_multistep_approvals_and_notifications() -> None:
    db = _DB()
    org_a, org_b, org_c = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    owner_a, mgr_a, owner_b, owner_c = [str(uuid.uuid4()) for _ in range(4)]

    db.db["organizations"] = [
        {"id": org_a, "name": "Org A"},
        {"id": org_b, "name": "Org B"},
        {"id": org_c, "name": "Org C"},
    ]
    db.db["organization_members"] = [
        {"id": str(uuid.uuid4()), "organization_id": org_a, "user_id": owner_a, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": org_a, "user_id": mgr_a, "role": "finance_manager"},
        {"id": str(uuid.uuid4()), "organization_id": org_b, "user_id": owner_b, "role": "owner"},
        {"id": str(uuid.uuid4()), "organization_id": org_c, "user_id": owner_c, "role": "owner"},
    ]

    ah = {"Authorization": f"Bearer {_token(owner_a, 'a@x.in')}"}
    amh = {"Authorization": f"Bearer {_token(mgr_a, 'm@x.in')}"}
    bh = {"Authorization": f"Bearer {_token(owner_b, 'b@x.in')}"}
    ch = {"Authorization": f"Bearer {_token(owner_c, 'c@x.in')}"}

    client = _client(db)
    try:
        # 1. Internal conversation hidden from external orgs
        internal = client.post(
            "/api/v1/collaboration/conversations",
            headers=ah,
            json={"conversation_type": "internal", "title": "Internal Finance", "participant_org_ids": [org_b]},
        ).json()
        assert client.get(f"/api/v1/collaboration/conversations/{internal['id']}", headers=bh).status_code == 404

        # 2. Transaction conversation shared between Org A & Org B, hidden from Org C
        tx_conv = client.post(
            "/api/v1/collaboration/conversations",
            headers=ah,
            json={"conversation_type": "transaction", "title": "PO-0001 Thread", "participant_org_ids": [org_b]},
        ).json()
        cid = tx_conv["id"]
        assert client.get(f"/api/v1/collaboration/conversations/{cid}", headers=bh).status_code == 200
        assert client.get(f"/api/v1/collaboration/conversations/{cid}", headers=ch).status_code == 404

        # 3. Messaging, edit-own-only, read receipt & search
        m1 = client.post(f"/api/v1/collaboration/conversations/{cid}/messages", headers=ah, json={"body": "Confirm dispatch date"}).json()
        assert client.patch(f"/api/v1/collaboration/messages/{m1['id']}", headers=bh, json={"body": "Tampered"}).status_code == 403
        assert client.patch(f"/api/v1/collaboration/messages/{m1['id']}", headers=ah, json={"body": "Confirm dispatch date ASAP"}).json()["is_edited"] is True
        assert client.post(f"/api/v1/collaboration/messages/{m1['id']}/read", headers=bh).status_code == 200
        assert len(client.get("/api/v1/collaboration/messages/search?q=dispatch", headers=bh).json()) == 1

        # 4. Task creation with past due date -> flagged overdue & notifies assignee
        t = client.post(
            "/api/v1/collaboration/tasks",
            headers=ah,
            json={"title": "Verify invoice", "category": "finance", "assigned_user_id": mgr_a, "due_date": "2020-01-01"},
        ).json()
        tasks = client.get("/api/v1/collaboration/tasks", headers=ah).json()
        assert tasks[0]["is_overdue"] is True
        assert client.get("/api/v1/collaboration/notifications/unread-count", headers=amh).json()["unread_count"] == 1

        # 5. Approval rule (2 steps >= ₹100,000) & separation of duties
        client.post(
            "/api/v1/collaboration/approval-rules",
            headers=ah,
            json={"name": "High-value PO", "approval_type": "purchase_order", "min_amount": 100000, "required_role": "finance_manager", "steps_required": 2},
        )
        apr = client.post(
            "/api/v1/collaboration/approvals",
            headers=ah,
            json={"approval_type": "purchase_order", "title": "PO ₹150k", "amount": 150000, "assigned_approver_id": mgr_a},
        ).json()
        aid = apr["id"]
        assert apr["total_steps"] == 2
        # Requester cannot self-approve
        assert client.post(f"/api/v1/collaboration/approvals/{aid}/approve", headers=ah, json={}).status_code == 403
        # Step 1 approved by finance manager -> still pending step 2
        s1 = client.post(f"/api/v1/collaboration/approvals/{aid}/approve", headers=amh, json={"notes": "Step 1 ok"}).json()
        assert s1["status"] == "pending"
        assert s1["current_step"] == 2
        # Reject requires reason
        assert client.post(f"/api/v1/collaboration/approvals/{aid}/reject", headers=amh, json={}).status_code == 400
        # Step 2 approved -> finalized
        s2 = client.post(f"/api/v1/collaboration/approvals/{aid}/approve", headers=amh, json={"notes": "Final ok"}).json()
        assert s2["status"] == "approved"

        # 6. Notifications mark all read & Activity log populated
        assert client.post("/api/v1/collaboration/notifications/read-all", headers=amh).json()["updated"] == 2
        assert client.get("/api/v1/collaboration/notifications/unread-count", headers=amh).json()["unread_count"] == 0
        assert len(client.get("/api/v1/collaboration/activity", headers=ah).json()) >= 4
    finally:
        app.dependency_overrides.clear()
