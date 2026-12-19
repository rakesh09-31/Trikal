"""Phase L tests: Security headers, correlation ID, admin metrics, migration RLS audit & secret scan."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from typing import Any
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import Settings, get_settings
from app.core.security import get_supabase_admin
from app.main import app

TEST_JWT_SECRET = "test-super-secret-jwt-key-for-tracex-ai-phase-l"
REPO_ROOT = Path(__file__).resolve().parents[3]


class _R:
    def __init__(self, data: Any) -> None:
        self.data = data


class _Q:
    def __init__(self, db: dict[str, list[dict[str, Any]]], table: str) -> None:
        self._db = db
        self._table = table
        self._filters: list[tuple[str, Any]] = []

    def select(self, *_a: Any) -> "_Q":
        return self

    def eq(self, col: str, val: Any) -> "_Q":
        self._filters.append((col, val))
        return self

    def execute(self) -> _R:
        rows = [dict(r) for r in self._db.get(self._table, []) if all(r.get(k) == v for k, v in self._filters)]
        if self._table == "organization_members":
            orgs = {o["id"]: o for o in self._db.get("organizations", [])}
            for m in rows:
                m["organizations"] = orgs.get(m["organization_id"])
        return _R(rows)


class _DB:
    def __init__(self, data: dict[str, list[dict[str, Any]]]) -> None:
        self.db = data

    def table(self, name: str) -> _Q:
        return _Q(self.db, name)


def _token(uid: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": uid, "email": email, "aud": "authenticated", "iat": now, "exp": now + timedelta(hours=1)},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def test_security_headers_and_correlation_id() -> None:
    client = TestClient(app)
    r = client.get("/api/v1/health", headers={"X-Request-Id": "req-test-123"})
    assert r.status_code == 200
    assert r.headers.get("X-Request-Id") == "req-test-123"
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert r.headers.get("Cache-Control") == "no-store"


def test_system_metrics_rbac_and_no_secret_exposure() -> None:
    org = str(uuid.uuid4())
    owner_uid = str(uuid.uuid4())
    viewer_uid = str(uuid.uuid4())
    db = _DB(
        {
            "organizations": [{"id": org, "name": "Apex"}],
            "organization_members": [
                {"id": str(uuid.uuid4()), "organization_id": org, "user_id": owner_uid, "role": "owner"},
                {"id": str(uuid.uuid4()), "organization_id": org, "user_id": viewer_uid, "role": "viewer"},
            ],
        }
    )
    app.dependency_overrides[get_settings] = lambda: Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-anon",
        SUPABASE_SERVICE_ROLE_KEY="super-secret-do-not-expose",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )
    app.dependency_overrides[get_supabase_admin] = lambda: db
    try:
        client = TestClient(app)
        # Unauthenticated denied
        assert client.get("/api/v1/system/metrics").status_code == 401
        # Viewer denied
        vh = {"Authorization": f"Bearer {_token(viewer_uid, 'v@x.in')}"}
        assert client.get("/api/v1/system/metrics", headers=vh).status_code == 403
        # Owner allowed, zero secret values in payload
        oh = {"Authorization": f"Bearer {_token(owner_uid, 'o@x.in')}"}
        r = client.get("/api/v1/system/metrics", headers=oh)
        assert r.status_code == 200
        assert "super-secret-do-not-expose" not in r.text
        assert r.json()["requests_total"] >= 1
    finally:
        app.dependency_overrides.clear()


def test_all_migrations_have_rls_and_no_destructive_sql() -> None:
    mig_dir = REPO_ROOT / "supabase" / "migrations"
    files = sorted(mig_dir.glob("*.sql"))
    assert len(files) >= 19

    created: set[str] = set()
    rls_enabled: set[str] = set()
    for f in files:
        sql = f.read_text(encoding="utf-8")
        assert not re.search(r"\b(drop\s+table|truncate\s+table)\b", sql, re.IGNORECASE), f"Destructive SQL in {f.name}"
        for m in re.finditer(r"^\s*create\s+table\s+if\s+not\s+exists\s+public\.([a-z0-9_]+)", sql, re.IGNORECASE | re.MULTILINE):
            created.add(m.group(1))
        for m in re.finditer(r"alter\s+table\s+public\.([a-z0-9_]+)\s+enable\s+row\s+level\s+security", sql, re.IGNORECASE):
            rls_enabled.add(m.group(1))

    missing = created - rls_enabled
    assert not missing, f"Tables missing RLS: {sorted(missing)}"


def test_frontend_source_has_no_backend_secrets() -> None:
    src_dir = REPO_ROOT / "frontend" / "src"
    forbidden = ("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_JWT_SECRET", "GEMINI_API_KEY", "sb_secret_")
    for p in src_dir.rglob("*"):
        if p.is_file() and p.suffix in {".ts", ".tsx", ".js", ".jsx", ".css", ".html"}:
            text = p.read_text(encoding="utf-8", errors="ignore")
            for token in forbidden:
                assert token not in text, f"Forbidden secret reference '{token}' found in {p}"
