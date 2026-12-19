"""Healthcheck endpoint for TRACEX AI."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
import httpx
from pydantic import BaseModel

from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


class IntegrationStatus(BaseModel):
    """Honest configuration status for external integrations."""

    supabase: str
    gemini: str


class HealthResponse(BaseModel):
    """Structured healthcheck payload."""

    application: str
    status: str
    api_version: str
    environment: str
    timestamp: str
    integrations: IntegrationStatus


@router.get("/health", response_model=HealthResponse, summary="Service healthcheck")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health, API version, UTC timestamp, and integration readiness."""
    return HealthResponse(
        application=settings.APP_NAME,
        status="ok",
        api_version="v1",
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc).isoformat(),
        integrations=IntegrationStatus(
            supabase="configured_untested" if settings.is_supabase_configured else "not_configured",
            gemini="configured_untested" if settings.is_gemini_configured else "not_configured",
        ),
    )


@router.get("/health/supabase", summary="Live Supabase connectivity & schema readiness check")
def get_supabase_health(settings: Settings = Depends(get_settings)) -> dict:
    """Actively probe Supabase Auth, PostgREST schema (`organizations`), and Storage without leaking secrets."""
    ts = datetime.now(timezone.utc).isoformat()
    base_url = (settings.SUPABASE_URL or "").rstrip("/")
    apikey = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_ANON_KEY or ""

    if not base_url or not apikey:
        return {
            "backend_status": "ok",
            "supabase_connected": False,
            "auth_status": "not_configured",
            "database_schema_ready": False,
            "storage_ready": False,
            "service_role_configured": bool(settings.SUPABASE_SERVICE_ROLE_KEY),
            "timestamp": ts,
        }

    headers = {"apikey": apikey, "Authorization": f"Bearer {apikey}"}
    auth_ok = False
    schema_ready = False
    storage_ok = False
    auth_detail = "unreachable"
    db_detail = "unreachable"
    storage_detail = "unreachable"

    try:
        with httpx.Client(timeout=5.0) as client:
            r_auth = client.get(f"{base_url}/auth/v1/health", headers={"apikey": apikey})
            auth_ok = r_auth.status_code == 200
            auth_detail = "ok" if auth_ok else f"http_{r_auth.status_code}"

            r_db = client.get(f"{base_url}/rest/v1/organizations?select=id&limit=1", headers=headers)
            if r_db.status_code in (200, 401, 403):
                schema_ready = r_db.status_code == 200
                db_detail = "ready" if schema_ready else f"auth_required_{r_db.status_code}"
            elif r_db.status_code == 404:
                schema_ready = False
                db_detail = "migrations_not_applied"
            else:
                db_detail = f"http_{r_db.status_code}"

            r_st = client.get(f"{base_url}/storage/v1/bucket", headers=headers)
            storage_ok = r_st.status_code == 200
            storage_detail = "ok" if storage_ok else f"http_{r_st.status_code}"
    except Exception:
        pass

    return {
        "backend_status": "ok",
        "supabase_connected": auth_ok,
        "auth_status": auth_detail,
        "database_schema_ready": schema_ready,
        "database_detail": db_detail,
        "storage_ready": storage_ok,
        "storage_detail": storage_detail,
        "service_role_configured": bool(settings.SUPABASE_SERVICE_ROLE_KEY),
        "timestamp": ts,
    }
