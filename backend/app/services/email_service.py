"""Transactional email service adapter with idempotency & honest unconfigured logging."""

import logging
import os
from typing import Any

import httpx
from supabase import Client

logger = logging.getLogger("tracex.email")


class EmailNotificationService:
    """Backend-only transactional email sender (Resend). Never blocks business operations."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase
        self._api_key = os.getenv("RESEND_API_KEY", "").strip()
        self._from_email = os.getenv("EMAIL_FROM", "TRACEX AI <notifications@tracex.ai>").strip()

    def send_idempotent(
        self,
        *,
        org_id: str | None,
        recipient_email: str,
        subject: str,
        html_body: str,
        event_type: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        # Avoid duplicate emails for the same event
        existing = (
            self._supabase.table("email_notification_logs")
            .select("*")
            .eq("idempotency_key", idempotency_key)
            .execute()
        ).data or []
        if existing:
            return existing[0]

        status_val = "not_configured"
        provider_resp = "RESEND_API_KEY not configured; email not sent."

        if self._api_key and recipient_email:
            try:
                with httpx.Client(timeout=6.0) as client:
                    r = client.post(
                        "https://api.resend.com/emails",
                        headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
                        json={
                            "from": self._from_email,
                            "to": [recipient_email],
                            "subject": subject,
                            "html": html_body,
                        },
                    )
                if r.status_code in (200, 201):
                    status_val = "sent"
                    provider_resp = f"http_{r.status_code}"
                else:
                    status_val = "failed"
                    provider_resp = f"http_{r.status_code}"
            except Exception as exc:
                logger.warning("Email send failed (%s): %s", event_type, exc)
                status_val = "failed"
                provider_resp = str(exc)[:200]

        return (
            self._supabase.table("email_notification_logs")
            .insert(
                {
                    "organization_id": org_id,
                    "recipient_email": recipient_email,
                    "subject": subject,
                    "event_type": event_type,
                    "idempotency_key": idempotency_key,
                    "provider": "resend",
                    "status": status_val,
                    "provider_response": provider_resp,
                }
            )
            .execute()
        ).data[0]
