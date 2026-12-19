"""Admin-only operational metrics endpoint for Phase L (real runtime counters only)."""

from datetime import datetime, timezone
import time

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.security import OrganizationMembership, require_org_membership

router = APIRouter(tags=["system"])

_STARTED_AT = datetime.now(timezone.utc).isoformat()
_STARTED_MONOTONIC = time.monotonic()
METRICS: dict[str, int] = {
    "requests_total": 0,
    "errors_4xx": 0,
    "errors_5xx": 0,
}


def record_request_metric(status_code: int) -> None:
    METRICS["requests_total"] += 1
    if 400 <= status_code < 500:
        METRICS["errors_4xx"] += 1
    elif status_code >= 500:
        METRICS["errors_5xx"] += 1


@router.get("/system/metrics")
def get_system_metrics(
    membership: OrganizationMembership = Depends(require_org_membership),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return real process-level operational metrics for owners and admins only."""
    if membership.role not in {"owner", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only organization owners or administrators can view system metrics.",
        )
    return {
        "started_at": _STARTED_AT,
        "uptime_seconds": round(time.monotonic() - _STARTED_MONOTONIC, 2),
        "requests_total": METRICS["requests_total"],
        "errors_4xx": METRICS["errors_4xx"],
        "errors_5xx": METRICS["errors_5xx"],
        "environment": settings.APP_ENV,
        "dependencies": {
            "supabase_url_configured": bool(settings.SUPABASE_URL),
            "supabase_service_key_configured": bool(settings.SUPABASE_SERVICE_ROLE_KEY),
            "gemini_api_key_configured": bool(settings.GEMINI_API_KEY),
        },
        "note": "In-process counters since last server start; no synthetic uptime percentages.",
    }
