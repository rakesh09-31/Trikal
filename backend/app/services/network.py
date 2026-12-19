"""Service layer for Phase A: Business Profiles, Team Roles, and B2B Industry Network."""

import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.network import (
    INDUSTRY_TAXONOMY,
    BusinessProfileResponse,
    BusinessProfileUpsert,
    ConnectionCreateRequest,
    ConnectionResponse,
    ConnectionUpdateRequest,
    IndustryItem,
    InvitationItem,
    InviteMemberRequest,
    PublicBusinessCard,
    ReportOrganizationRequest,
    TeamMemberItem,
    TeamOverviewResponse,
)

logger = logging.getLogger("tracex.network")

ADMIN_ROLES = {"owner", "admin"}


def _require_admin(role: str) -> None:
    if role not in ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only organization owners or administrators can perform this action.",
        )


class NetworkAndProfileService:
    """Organization-scoped business profile, team RBAC, and B2B discovery service."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _log_audit(
        self, org_id: str, actor_id: str, action: str, details: dict[str, Any]
    ) -> None:
        try:
            self._supabase.table("audit_logs").insert(
                {
                    "organization_id": org_id,
                    "actor_id": actor_id,
                    "action": action,
                    "details": details,
                }
            ).execute()
        except Exception as exc:
            logger.warning("Audit log write failed for %s: %s", action, exc)

    # ---------- Business Profile ----------

    def get_profile(self, org_id: str, org_name: str) -> BusinessProfileResponse:
        res = (
            self._supabase.table("business_profiles")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            return BusinessProfileResponse(
                organization_id=org_id,
                company_name=org_name,
                verification_status="unverified",
            )
        r = res.data[0]
        return BusinessProfileResponse(
            id=str(r["id"]),
            organization_id=str(r["organization_id"]),
            company_name=str(r["company_name"]),
            logo_url=r.get("logo_url"),
            description=r.get("description"),
            business_roles=list(r.get("business_roles") or []),
            business_category=r.get("business_category"),
            industry=r.get("industry"),
            sub_industry=r.get("sub_industry"),
            year_established=r.get("year_established"),
            registered_address=r.get("registered_address"),
            operating_locations=list(r.get("operating_locations") or []),
            city=r.get("city"),
            state=r.get("state"),
            pin_code=r.get("pin_code"),
            contact_email=r.get("contact_email"),
            contact_phone=r.get("contact_phone"),
            website=r.get("website"),
            gstin=r.get("gstin"),
            cin=r.get("cin"),
            udyam_number=r.get("udyam_number"),
            certifications=list(r.get("certifications") or []),
            products_manufactured=list(r.get("products_manufactured") or []),
            products_supplied=list(r.get("products_supplied") or []),
            services_offered=list(r.get("services_offered") or []),
            production_capacity=r.get("production_capacity"),
            minimum_order_quantity=r.get("minimum_order_quantity"),
            delivery_locations=list(r.get("delivery_locations") or []),
            payment_terms=r.get("payment_terms"),
            verification_status=str(r.get("verification_status") or "unverified"),
            is_discoverable=bool(r.get("is_discoverable", True)),
            created_at=str(r["created_at"]) if r.get("created_at") else None,
            updated_at=str(r["updated_at"]) if r.get("updated_at") else None,
        )

    def upsert_profile(
        self,
        org_id: str,
        actor_id: str,
        actor_role: str,
        payload: BusinessProfileUpsert,
    ) -> BusinessProfileResponse:
        _require_admin(actor_role)
        data = payload.model_dump()
        data["organization_id"] = org_id

        existing = (
            self._supabase.table("business_profiles")
            .select("id, verification_status")
            .eq("organization_id", org_id)
            .execute()
        )
        if existing.data:
            # Never auto-verify merely because registration numbers are supplied
            self._supabase.table("business_profiles").update(data).eq(
                "organization_id", org_id
            ).execute()
            action = "business_profile.updated"
        else:
            data["verification_status"] = "unverified"
            self._supabase.table("business_profiles").insert(data).execute()
            action = "business_profile.created"

        self._log_audit(org_id, actor_id, action, {"company_name": payload.company_name})
        return self.get_profile(org_id, payload.company_name)

    # ---------- Team & Roles ----------

    def get_team(self, org_id: str) -> TeamOverviewResponse:
        m_res = (
            self._supabase.table("organization_members")
            .select("id, user_id, role, created_at")
            .eq("organization_id", org_id)
            .execute()
        )
        i_res = (
            self._supabase.table("organization_invitations")
            .select("id, email, role, status, created_at")
            .eq("organization_id", org_id)
            .execute()
        )
        members = [
            TeamMemberItem(
                id=str(m["id"]),
                user_id=str(m["user_id"]),
                role=str(m["role"]),  # type: ignore[arg-type]
                created_at=str(m["created_at"]) if m.get("created_at") else None,
            )
            for m in (m_res.data or [])
        ]
        invites = [
            InvitationItem(
                id=str(inv["id"]),
                email=str(inv["email"]),
                role=str(inv["role"]),  # type: ignore[arg-type]
                status=str(inv["status"]),
                created_at=str(inv["created_at"]) if inv.get("created_at") else None,
            )
            for inv in (i_res.data or [])
        ]
        return TeamOverviewResponse(members=members, invitations=invites)

    def invite_member(
        self, org_id: str, actor_id: str, actor_role: str, payload: InviteMemberRequest
    ) -> InvitationItem:
        _require_admin(actor_role)
        if payload.role == "owner":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot invite a new member directly as owner.",
            )
        email = payload.email.strip().lower()
        res = (
            self._supabase.table("organization_invitations")
            .insert(
                {
                    "organization_id": org_id,
                    "email": email,
                    "role": payload.role,
                    "status": "pending",
                    "invited_by": actor_id,
                }
            )
            .execute()
        )
        row = res.data[0]
        self._log_audit(org_id, actor_id, "member.invited", {"email": email, "role": payload.role})
        return InvitationItem(
            id=str(row["id"]),
            email=email,
            role=payload.role,
            status="pending",
            created_at=str(row["created_at"]) if row.get("created_at") else None,
        )

    def update_member_role(
        self, org_id: str, actor_id: str, actor_role: str, member_id: str, new_role: str
    ) -> TeamMemberItem:
        _require_admin(actor_role)
        existing_res = (
            self._supabase.table("organization_members")
            .select("*")
            .eq("id", member_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not existing_res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Team member not found in this organization.",
            )
        existing = existing_res.data[0]
        if existing["role"] == "owner" and new_role != "owner":
            owners = (
                self._supabase.table("organization_members")
                .select("id")
                .eq("organization_id", org_id)
                .eq("role", "owner")
                .execute()
            )
            if len(owners.data or []) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot demote the last owner of the organization.",
                )

        upd = (
            self._supabase.table("organization_members")
            .update({"role": new_role})
            .eq("id", member_id)
            .eq("organization_id", org_id)
            .execute()
        )
        row = upd.data[0]
        self._log_audit(
            org_id,
            actor_id,
            "member.role_updated",
            {"member_id": member_id, "previous_role": existing["role"], "new_role": new_role},
        )
        return TeamMemberItem(
            id=str(row["id"]),
            user_id=str(row["user_id"]),
            role=str(row["role"]),  # type: ignore[arg-type]
            created_at=str(row["created_at"]) if row.get("created_at") else None,
        )

    def remove_member(
        self, org_id: str, actor_id: str, actor_role: str, member_id: str
    ) -> dict[str, Any]:
        _require_admin(actor_role)
        existing_res = (
            self._supabase.table("organization_members")
            .select("*")
            .eq("id", member_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not existing_res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Team member not found in this organization.",
            )
        if existing_res.data[0]["role"] == "owner":
            owners = (
                self._supabase.table("organization_members")
                .select("id")
                .eq("organization_id", org_id)
                .eq("role", "owner")
                .execute()
            )
            if len(owners.data or []) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot remove the last owner of the organization.",
                )
        self._supabase.table("organization_members").delete().eq("id", member_id).eq(
            "organization_id", org_id
        ).execute()
        self._log_audit(org_id, actor_id, "member.removed", {"member_id": member_id})
        return {"deleted": True, "id": member_id}

    # ---------- Industry Directory & Discovery ----------

    def list_industries(self) -> list[IndustryItem]:
        res = self._supabase.table("business_profiles").select("industry, is_discoverable").execute()
        counts: dict[str, int] = {}
        for row in res.data or []:
            if not row.get("is_discoverable", True):
                continue
            ind = str(row.get("industry") or "").strip()
            if ind:
                counts[ind] = counts.get(ind, 0) + 1

        all_names = list(INDUSTRY_TAXONOMY)
        for k in counts:
            if k not in all_names:
                all_names.append(k)
        return [IndustryItem(name=name, business_count=counts.get(name, 0)) for name in all_names]

    def _org_connections_map(self, org_id: str) -> dict[str, dict[str, Any]]:
        out_res = (
            self._supabase.table("business_connections")
            .select("*")
            .eq("requester_org_id", org_id)
            .execute()
        )
        in_res = (
            self._supabase.table("business_connections")
            .select("*")
            .eq("recipient_org_id", org_id)
            .execute()
        )
        mapping: dict[str, dict[str, Any]] = {}
        for r in out_res.data or []:
            mapping[str(r["recipient_org_id"])] = r
        for r in in_res.data or []:
            mapping[str(r["requester_org_id"])] = r
        return mapping

    def discover_businesses(
        self,
        org_id: str,
        search: str | None = None,
        industry: str | None = None,
        business_role: str | None = None,
        state: str | None = None,
        city: str | None = None,
    ) -> list[PublicBusinessCard]:
        res = self._supabase.table("business_profiles").select("*").execute()
        conn_map = self._org_connections_map(org_id)

        cards: list[PublicBusinessCard] = []
        for r in res.data or []:
            peer_id = str(r["organization_id"])
            if peer_id == org_id or not bool(r.get("is_discoverable", True)):
                continue
            if industry and str(r.get("industry") or "").lower() != industry.strip().lower():
                continue
            if business_role and business_role.strip().lower() not in [
                str(br).lower() for br in (r.get("business_roles") or [])
            ]:
                continue
            if state and state.strip().lower() not in str(r.get("state") or "").lower():
                continue
            if city and city.strip().lower() not in str(r.get("city") or "").lower():
                continue
            if search and search.strip():
                needle = search.strip().lower()
                hay = " ".join(
                    [
                        str(r.get("company_name") or ""),
                        str(r.get("description") or ""),
                        str(r.get("industry") or ""),
                        " ".join(r.get("products_manufactured") or []),
                        " ".join(r.get("products_supplied") or []),
                        " ".join(r.get("services_offered") or []),
                    ]
                ).lower()
                if needle not in hay:
                    continue

            conn = conn_map.get(peer_id)
            cards.append(
                PublicBusinessCard(
                    organization_id=peer_id,
                    company_name=str(r["company_name"]),
                    logo_url=r.get("logo_url"),
                    description=r.get("description"),
                    business_roles=list(r.get("business_roles") or []),
                    industry=r.get("industry"),
                    sub_industry=r.get("sub_industry"),
                    city=r.get("city"),
                    state=r.get("state"),
                    products_manufactured=list(r.get("products_manufactured") or []),
                    products_supplied=list(r.get("products_supplied") or []),
                    services_offered=list(r.get("services_offered") or []),
                    certifications=list(r.get("certifications") or []),
                    minimum_order_quantity=r.get("minimum_order_quantity"),
                    verification_status=str(r.get("verification_status") or "unverified"),
                    connection_status=str(conn["status"]) if conn else None,
                    connection_id=str(conn["id"]) if conn else None,
                )
            )
        return cards

    # ---------- B2B Connections ----------

    def list_connections(self, org_id: str) -> list[ConnectionResponse]:
        out_res = (
            self._supabase.table("business_connections")
            .select("*")
            .eq("requester_org_id", org_id)
            .execute()
        )
        in_res = (
            self._supabase.table("business_connections")
            .select("*")
            .eq("recipient_org_id", org_id)
            .execute()
        )
        prof_res = self._supabase.table("business_profiles").select(
            "organization_id, company_name, industry, city, state"
        ).execute()
        profiles = {str(p["organization_id"]): p for p in (prof_res.data or [])}

        items: list[ConnectionResponse] = []
        for r in list(out_res.data or []) + list(in_res.data or []):
            is_outgoing = str(r["requester_org_id"]) == org_id
            peer_id = str(r["recipient_org_id"] if is_outgoing else r["requester_org_id"])
            p = profiles.get(peer_id, {})
            loc = ", ".join(x for x in [p.get("city"), p.get("state")] if x) or None
            items.append(
                ConnectionResponse(
                    id=str(r["id"]),
                    requester_org_id=str(r["requester_org_id"]),
                    recipient_org_id=str(r["recipient_org_id"]),
                    peer_org_id=peer_id,
                    peer_company_name=str(p.get("company_name") or peer_id[:8]),
                    peer_industry=p.get("industry"),
                    peer_location=loc,
                    direction="outgoing" if is_outgoing else "incoming",
                    relationship_tag=str(r.get("relationship_tag") or "partner"),
                    note=r.get("note"),
                    status=str(r.get("status") or "pending"),  # type: ignore[arg-type]
                    created_at=str(r["created_at"]) if r.get("created_at") else None,
                )
            )
        return items

    def send_connection(
        self, org_id: str, actor_id: str, payload: ConnectionCreateRequest
    ) -> ConnectionResponse:
        if payload.recipient_org_id == org_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot connect an organization to itself.",
            )
        existing = self._org_connections_map(org_id).get(payload.recipient_org_id)
        if existing and existing.get("status") in {"pending", "accepted", "blocked"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A connection already exists with status '{existing['status']}'.",
            )
        res = (
            self._supabase.table("business_connections")
            .insert(
                {
                    "requester_org_id": org_id,
                    "recipient_org_id": payload.recipient_org_id,
                    "relationship_tag": payload.relationship_tag,
                    "note": payload.note,
                    "status": "pending",
                    "created_by": actor_id,
                }
            )
            .execute()
        )
        row = res.data[0]
        self._log_audit(
            org_id,
            actor_id,
            "connection.requested",
            {"recipient_org_id": payload.recipient_org_id, "connection_id": str(row["id"])},
        )
        return next(c for c in self.list_connections(org_id) if c.id == str(row["id"]))

    def update_connection(
        self, org_id: str, actor_id: str, connection_id: str, payload: ConnectionUpdateRequest
    ) -> ConnectionResponse:
        res = (
            self._supabase.table("business_connections")
            .select("*")
            .eq("id", connection_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found.")
        conn = res.data[0]
        if org_id not in {str(conn["requester_org_id"]), str(conn["recipient_org_id"])}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

        updates: dict[str, Any] = {"status": payload.status, "responded_by": actor_id}
        if payload.relationship_tag is not None:
            updates["relationship_tag"] = payload.relationship_tag
        self._supabase.table("business_connections").update(updates).eq("id", connection_id).execute()
        self._log_audit(
            org_id,
            actor_id,
            "connection.updated",
            {"connection_id": connection_id, "new_status": payload.status},
        )
        return next(c for c in self.list_connections(org_id) if c.id == connection_id)

    def delete_connection(
        self, org_id: str, actor_id: str, connection_id: str
    ) -> dict[str, Any]:
        res = (
            self._supabase.table("business_connections")
            .select("*")
            .eq("id", connection_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found.")
        conn = res.data[0]
        if org_id not in {str(conn["requester_org_id"]), str(conn["recipient_org_id"])}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
        self._supabase.table("business_connections").delete().eq("id", connection_id).execute()
        self._log_audit(org_id, actor_id, "connection.removed", {"connection_id": connection_id})
        return {"deleted": True, "id": connection_id}

    def report_organization(
        self, org_id: str, actor_id: str, payload: ReportOrganizationRequest
    ) -> dict[str, Any]:
        if payload.reported_org_id == org_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot report own organization.")
        res = (
            self._supabase.table("organization_reports")
            .insert(
                {
                    "reporter_org_id": org_id,
                    "reported_org_id": payload.reported_org_id,
                    "reason": payload.reason,
                    "details": payload.details,
                    "reported_by": actor_id,
                }
            )
            .execute()
        )
        return {"reported": True, "id": str(res.data[0]["id"])}
