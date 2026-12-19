"""Tests for TRACEX AI Instagram-inspired social platform backend APIs."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-social"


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

    def delete(self) -> "_Q":
        self._op = "delete"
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
        if self._op == "delete":
            self._db[self._table] = [r for r in rows if not all(r.get(k) == v for k, v in self._filters)]
            return _R([])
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
            "business_profiles": [],
            "business_connections": [],
            "social_posts": [],
            "social_post_likes": [],
            "social_post_saves": [],
            "social_post_comments": [],
            "social_stories": [],
        }

    def table(self, name: str) -> _Q:
        return _Q(self.db, name)


def _jwt(uid: str, email: str) -> str:
    return jwt.encode(
        {"sub": uid, "email": email, "aud": "authenticated", "exp": int((datetime.now(timezone.utc) + timedelta(minutes=30)).timestamp())},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def _settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-anon",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )


def test_social_posts_likes_comments_saves_stories_and_visibility() -> None:
    fake_db = _DB()
    app.dependency_overrides[get_settings] = _settings
    app.dependency_overrides[get_supabase_admin] = lambda: fake_db
    try:
        client = TestClient(app)
        tok_a = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 'a@abc.in')}"}
        tok_b = {"Authorization": f"Bearer {_jwt(str(uuid.uuid4()), 'b@xyz.in')}"}

        client.post("/api/v1/organizations/bootstrap", headers=tok_a, json={"organization_name": "ABC Manufacturing"})
        client.post("/api/v1/organizations/bootstrap", headers=tok_b, json={"organization_name": "XYZ Industries"})

        # Create public post and connections-only post
        pub = client.post(
            "/api/v1/social/posts",
            headers=tok_a,
            json={
                "category": "product_showcase",
                "caption": "New CNC machined steel shafts ready for dispatch.",
                "hashtags": ["#CNC", "Manufacturing"],
                "industry": "Manufacturing",
                "visibility": "public",
            },
        )
        assert pub.status_code == 201
        post_id = pub.json()["id"]

        priv = client.post(
            "/api/v1/social/posts",
            headers=tok_a,
            json={
                "category": "business_announcement",
                "caption": "Connections-only price list update.",
                "visibility": "connections",
            },
        )
        assert priv.status_code == 201

        # Org B sees public post, NOT connections-only post
        feed_b = client.get("/api/v1/social/feed?tab=for_you", headers=tok_b).json()
        assert len(feed_b) == 1
        assert feed_b[0]["id"] == post_id

        # Toggle like & save
        like1 = client.post(f"/api/v1/social/posts/{post_id}/like", headers=tok_b).json()
        assert like1 == {"liked": True, "likes_count": 1}
        like2 = client.post(f"/api/v1/social/posts/{post_id}/like", headers=tok_b).json()
        assert like2 == {"liked": False, "likes_count": 0}

        save1 = client.post(f"/api/v1/social/posts/{post_id}/save", headers=tok_b).json()
        assert save1 == {"saved": True}

        # Add comment
        cm = client.post(f"/api/v1/social/posts/{post_id}/comments", headers=tok_b, json={"content": "Interested in 100 units."})
        assert cm.status_code == 201

        # Story creation & listing
        st = client.post("/api/v1/social/stories", headers=tok_a, json={"title": "Line 2 online!", "story_type": "manufacturing_update"})
        assert st.status_code == 201
        assert len(client.get("/api/v1/social/stories", headers=tok_b).json()) == 1

        # Org B cannot delete Org A's post
        assert client.delete(f"/api/v1/social/posts/{post_id}", headers=tok_b).status_code == 403
        assert client.delete(f"/api/v1/social/posts/{post_id}", headers=tok_a).status_code == 200
    finally:
        app.dependency_overrides.clear()
