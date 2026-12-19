"""Supabase JWT verification, user extraction, and organization isolation dependencies."""

from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from supabase import Client, create_client

from app.core.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    """Verified identity extracted from a Supabase JWT."""

    user_id: str
    email: str | None = None
    full_name: str | None = None
    is_platform_admin: bool = False
    raw_claims: dict[str, Any] = {}


class OrganizationMembership(BaseModel):
    """Verified organization membership for the current user."""

    organization_id: str
    organization_name: str
    role: str
    gstin: str | None = None
    pan: str | None = None
    address: str | None = None


@lru_cache(maxsize=4)
def _get_jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(jwks_url, cache_keys=True)


def verify_supabase_jwt(token: str, settings: Settings) -> AuthenticatedUser:
    """Validate a Supabase access token's signature, expiration, and claims."""
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token header.",
        ) from exc

    alg = str(header.get("alg", "HS256")).upper()

    try:
        if alg.startswith("HS"):
            if not settings.SUPABASE_JWT_SECRET.strip():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Backend JWT verification is not configured (missing SUPABASE_JWT_SECRET).",
                )
            claims = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=[alg],
                audience="authenticated",
                options={"require": ["sub", "exp"]},
            )
        else:
            if not settings.SUPABASE_URL.strip():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Backend JWKS verification is not configured (missing SUPABASE_URL).",
                )
            jwks_url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
            signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                audience="authenticated",
                options={"require": ["sub", "exp"]},
            )
    except HTTPException:
        raise
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or untrusted authentication token.",
        ) from exc

    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing subject (sub).",
        )

    user_meta = claims.get("user_metadata") or {}
    full_name = user_meta.get("full_name") if isinstance(user_meta, dict) else None
    app_meta = claims.get("app_metadata") or {}
    is_platform_admin = bool(app_meta.get("is_platform_admin")) if isinstance(app_meta, dict) else False

    return AuthenticatedUser(
        user_id=str(user_id),
        email=claims.get("email"),
        full_name=full_name,
        is_platform_admin=is_platform_admin,
        raw_claims=claims,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """FastAPI dependency that enforces a valid Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization Bearer token.",
        )
    return verify_supabase_jwt(credentials.credentials, settings)


def require_platform_admin(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Enforce that the authenticated user has platform administrator privileges."""
    if not user.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: platform administrator privileges required.",
        )
    return user


def get_supabase_admin(settings: Settings = Depends(get_settings)) -> Client:
    """Return a backend-only Supabase client authenticated with the service role key."""
    if not settings.SUPABASE_URL.strip() or not settings.SUPABASE_SERVICE_ROLE_KEY.strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase backend client is not configured (missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY).",
        )
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)


def get_user_memberships(supabase: Client, user_id: str) -> list[OrganizationMembership]:
    """Fetch all organizations the verified user belongs to."""
    response = (
        supabase.table("organization_members")
        .select("role, organizations(id, name, gstin, pan, address)")
        .eq("user_id", user_id)
        .execute()
    )
    rows = response.data or []
    memberships: list[OrganizationMembership] = []
    for row in rows:
        org = row.get("organizations")
        if not isinstance(org, dict):
            continue
        memberships.append(
            OrganizationMembership(
                organization_id=str(org["id"]),
                organization_name=str(org["name"]),
                role=str(row["role"]),
                gstin=org.get("gstin"),
                pan=org.get("pan"),
                address=org.get("address"),
            )
        )
    return memberships


def require_org_membership(
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
) -> OrganizationMembership:
    """Enforce that the authenticated user belongs to an organization (and validate X-Organization-Id if supplied)."""
    memberships = get_user_memberships(supabase, user.user_id)
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User does not belong to any organization. Complete organization setup first.",
        )

    if x_organization_id:
        for membership in memberships:
            if membership.organization_id == x_organization_id:
                return membership
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you are not a member of the requested organization.",
        )

    return memberships[0]


def require_platform_admin(
    user: AuthenticatedUser = Depends(get_current_user),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """Require an explicitly granted platform administrator identity."""
    allowlist = {
        email.strip().lower()
        for email in settings.PLATFORM_ADMIN_EMAILS.split(",")
        if email.strip()
    }
    email_allowed = bool(user.email and user.email.lower() in allowlist)

    table_granted = False
    try:
        rows = (
            supabase.table("platform_admins")
            .select("user_id,is_active")
            .eq("user_id", user.user_id)
            .eq("is_active", True)
            .execute()
            .data
            or []
        )
        table_granted = bool(rows)
    except Exception:
        table_granted = False

    if not user.is_platform_admin and not email_allowed and not table_granted:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator privileges are required.",
        )
    return user
