"""Authentication profile and organization bootstrap endpoints."""

from fastapi import APIRouter, Depends, Header
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    get_current_user,
    get_supabase_admin,
)
from app.services.organizations import (
    BootstrapOrganizationRequest,
    BootstrapOrganizationResponse,
    MeResponse,
    OrganizationService,
)

router = APIRouter(tags=["auth"])


@router.get("/me", response_model=MeResponse, summary="Get authenticated user profile and organizations")
def get_me(
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
) -> MeResponse:
    """Return the authenticated user's profile and verified organization memberships."""
    service = OrganizationService(supabase)
    return service.get_me(user, requested_org_id=x_organization_id)


@router.post(
    "/organizations/bootstrap",
    response_model=BootstrapOrganizationResponse,
    summary="Idempotently bootstrap initial organization for authenticated user",
)
def bootstrap_organization(
    payload: BootstrapOrganizationRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
) -> BootstrapOrganizationResponse:
    """Create an organization and owner membership for the verified JWT user."""
    service = OrganizationService(supabase)
    return service.bootstrap(user, payload)
