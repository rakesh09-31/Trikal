"""Organization bootstrap and user profile service."""

import logging

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_user_memberships,
)

logger = logging.getLogger("tracex.organizations")


class BootstrapOrganizationRequest(BaseModel):
    """Payload for creating the authenticated user's initial organization."""

    organization_name: str = Field(..., min_length=2, max_length=160)
    full_name: str | None = Field(default=None, max_length=120)
    gstin: str | None = Field(default=None, max_length=20)
    pan: str | None = Field(default=None, max_length=15)
    address: str | None = Field(default=None, max_length=500)


class UserProfile(BaseModel):
    """Authenticated user profile returned to the frontend."""

    id: str
    email: str | None = None
    full_name: str | None = None
    is_platform_admin: bool = False


class MeResponse(BaseModel):
    """Response for GET /api/v1/me."""

    user: UserProfile
    organizations: list[OrganizationMembership]
    active_organization: OrganizationMembership | None = None


class BootstrapOrganizationResponse(BaseModel):
    """Response for POST /api/v1/organizations/bootstrap."""

    created: bool
    organization: OrganizationMembership
    user: UserProfile


class OrganizationService:
    """Handles idempotent organization creation and membership resolution."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def get_me(
        self,
        user: AuthenticatedUser,
        requested_org_id: str | None = None,
    ) -> MeResponse:
        memberships = get_user_memberships(self._supabase, user.user_id)

        active: OrganizationMembership | None = None
        if requested_org_id:
            active = next(
                (m for m in memberships if m.organization_id == requested_org_id),
                None,
            )
            if active is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: you are not a member of the requested organization.",
                )
        elif memberships:
            active = memberships[0]

        return MeResponse(
            user=UserProfile(
                id=user.user_id,
                email=user.email,
                full_name=user.full_name,
                is_platform_admin=user.is_platform_admin,
            ),
            organizations=memberships,
            active_organization=active,
        )

    def bootstrap(
        self,
        user: AuthenticatedUser,
        payload: BootstrapOrganizationRequest,
    ) -> BootstrapOrganizationResponse:
        existing_memberships = get_user_memberships(self._supabase, user.user_id)
        if existing_memberships:
            logger.info(
                "Idempotent bootstrap: user %s already belongs to organization %s",
                user.user_id,
                existing_memberships[0].organization_id,
            )
            return BootstrapOrganizationResponse(
                created=False,
                organization=existing_memberships[0],
                user=UserProfile(
                    id=user.user_id,
                    email=user.email,
                    full_name=payload.full_name or user.full_name,
                ),
            )

        org_name = payload.organization_name.strip()
        if not org_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Organization name cannot be blank.",
            )

        # Update user metadata if full_name was supplied
        effective_full_name = (payload.full_name or user.full_name or "").strip() or None
        if payload.full_name and payload.full_name.strip() != (user.full_name or ""):
            try:
                self._supabase.auth.admin.update_user_by_id(
                    user.user_id,
                    {"user_metadata": {"full_name": payload.full_name.strip()}},
                )
            except Exception as exc:
                logger.warning(
                    "Non-fatal: could not sync user_metadata for %s: %s",
                    user.user_id,
                    exc,
                )

        # Create organization with created_by derived strictly from verified JWT
        org_insert = (
            self._supabase.table("organizations")
            .insert(
                {
                    "name": org_name,
                    "gstin": payload.gstin.strip() if payload.gstin else None,
                    "pan": payload.pan.strip() if payload.pan else None,
                    "address": payload.address.strip() if payload.address else None,
                    "created_by": user.user_id,
                }
            )
            .execute()
        )
        if not org_insert.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create organization record.",
            )

        org_row = org_insert.data[0]
        org_id = str(org_row["id"])

        try:
            self._supabase.table("organization_members").insert(
                {
                    "organization_id": org_id,
                    "user_id": user.user_id,
                    "role": "owner",
                }
            ).execute()
        except Exception as exc:
            # Roll back orphaned organization if membership creation failed
            self._supabase.table("organizations").delete().eq("id", org_id).execute()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create organization owner membership.",
            ) from exc

        # Record audit event (best-effort)
        try:
            self._supabase.table("audit_logs").insert(
                {
                    "organization_id": org_id,
                    "actor_id": user.user_id,
                    "action": "organization.bootstrapped",
                    "details": {"organization_name": org_name},
                }
            ).execute()
        except Exception as exc:
            logger.warning("Failed to write bootstrap audit log: %s", exc)

        membership = OrganizationMembership(
            organization_id=org_id,
            organization_name=str(org_row["name"]),
            role="owner",
            gstin=org_row.get("gstin"),
            pan=org_row.get("pan"),
            address=org_row.get("address"),
        )

        return BootstrapOrganizationResponse(
            created=True,
            organization=membership,
            user=UserProfile(
                id=user.user_id,
                email=user.email,
                full_name=effective_full_name,
            ),
        )
