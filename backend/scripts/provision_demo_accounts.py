"""Provision the 15 TRACEX demo company accounts through Supabase Auth Admin API.

Requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in the secure backend environment.
Credentials are written only to backend/demo_credentials.local.json (git-ignored).
"""

from __future__ import annotations

import json
import secrets
import string
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

import os

DEMO_COMPANIES = [
    ("demo-bharat-steel", "Bharat Steel Works (Demo)", "demo-bsw@example.com"),
    ("demo-shakti-cement", "Shakti Cement Industries (Demo)", "demo-sci@example.com"),
    ("demo-voltedge", "VoltEdge Electricals (Demo)", "demo-ve@example.com"),
    ("demo-kavach-machines", "Kavach Industrial Machines (Demo)", "demo-kim@example.com"),
    ("demo-wheelcraft", "WheelCraft Components (Demo)", "demo-wc@example.com"),
    ("demo-neelam-chemicals", "Neelam Chemical Works (Demo)", "demo-ncw@example.com"),
    ("demo-polynova", "PolyNova Plastics (Demo)", "demo-pnp@example.com"),
    ("demo-packsure", "PackSure Industries (Demo)", "demo-psi@example.com"),
    ("demo-vardhan-construction", "Vardhan Construction Supply (Demo)", "demo-vcs@example.com"),
    ("demo-sutra-textiles", "Sutra Textile Mills (Demo)", "demo-stm@example.com"),
    ("demo-mechforge", "MechForge Engineering (Demo)", "demo-mfe@example.com"),
    ("demo-indusequip", "IndusEquip Distributors (Demo)", "demo-ied@example.com"),
    ("demo-titanfast", "TitanFast Engineering (Demo)", "demo-tfe@example.com"),
    ("demo-aquaflow", "AquaFlow Industrial Pumps (Demo)", "demo-aip@example.com"),
    ("demo-safecore", "SafeCore Industrial Safety (Demo)", "demo-sis@example.com"),
]


def secure_password() -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return "".join(secrets.choice(alphabet) for _ in range(24))


def main() -> None:
    url = os.getenv("SUPABASE_URL", "").strip()
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not service_key or "your-project-ref" in url:
        raise SystemExit("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY. No accounts were created.")

    supabase = create_client(url, service_key)
    credentials: list[dict[str, str]] = []

    for demo_key, company_name, email in DEMO_COMPANIES:
        org_rows = (
            supabase.table("organizations")
            .select("id,name")
            .eq("demo_key", demo_key)
            .execute()
            .data
            or []
        )
        if not org_rows:
            raise SystemExit(f"Seed migration did not create organization for {demo_key}. Apply migration 0021 first.")

        org_id = str(org_rows[0]["id"])
        existing = supabase.auth.admin.list_users()
        user = next((u for u in existing if getattr(u, "email", None) == email), None)

        password = secure_password()
        if user is None:
            created = supabase.auth.admin.create_user({
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {
                    "full_name": company_name,
                    "demo_account": True,
                },
            })
            user = created.user
            credentials.append({
                "company": company_name,
                "email": email,
                "password": password,
                "organization_id": org_id,
            })
        else:
            user_id = str(user.id)
            credentials.append({
                "company": company_name,
                "email": email,
                "password": "Existing password unchanged",
                "organization_id": org_id,
            })

        user_id = str(user.id)
        existing_member = (
            supabase.table("organization_members")
            .select("id")
            .eq("organization_id", org_id)
            .eq("user_id", user_id)
            .execute()
            .data
            or []
        )
        if not existing_member:
            supabase.table("organization_members").insert({
                "organization_id": org_id,
                "user_id": user_id,
                "role": "owner",
            }).execute()

    output = Path(__file__).resolve().parents[1] / "demo_credentials.local.json"
    output.write_text(json.dumps({
        "warning": "DEMO ONLY. Never use these credentials for real procurement.",
        "accounts": credentials,
    }, indent=2), encoding="utf-8")
    print(f"Provisioned or verified {len(DEMO_COMPANIES)} demo accounts.")
    print(f"Local credentials: {output}")


if __name__ == "__main__":
    main()
