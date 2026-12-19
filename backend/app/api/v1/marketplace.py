"""FastAPI routes for the Industrial B2B Marketplace, Shopping Cart, Delivery Addresses & Checkout."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.marketplace import (
    CartItemAdd,
    CartItemUpdate,
    CheckoutRequest,
    DeliveryAddressCreate,
    MarketplaceRfqCreate,
)
from app.services.marketplace import MarketplaceService

router = APIRouter(tags=["marketplace"])


@router.get("/marketplace/products")
def list_marketplace_products(
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    purchase_method: str | None = Query(default=None),
    sort: str = Query(default="newest"),
    brand: str | None = Query(default=None),
    location: str | None = Query(default=None),
    in_stock: bool | None = Query(default=None),
    min_price: float | None = Query(default=None),
    max_price: float | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return MarketplaceService(supabase).list_marketplace_products(
        membership.organization_id,
        search,
        industry,
        purchase_method,
        sort,
        brand=brand,
        location=location,
        in_stock=in_stock,
        min_price=min_price,
        max_price=max_price,
    )


@router.get("/marketplace/cart")
def get_cart(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).get_cart(membership.organization_id)


@router.post("/marketplace/cart/items", status_code=201)
def add_cart_item(
    payload: CartItemAdd,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).add_to_cart(membership.organization_id, membership.role, payload)


@router.patch("/marketplace/cart/items/{item_id}")
def update_cart_item(
    item_id: str,
    payload: CartItemUpdate,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).update_cart_item(membership.organization_id, membership.role, item_id, payload)


@router.delete("/marketplace/cart/items/{item_id}")
def remove_cart_item(
    item_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).remove_cart_item(membership.organization_id, membership.role, item_id)


@router.delete("/marketplace/cart")
def clear_cart(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).clear_cart(membership.organization_id, membership.role)


@router.get("/marketplace/addresses")
def list_addresses(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return MarketplaceService(supabase).list_addresses(membership.organization_id)


@router.post("/marketplace/addresses", status_code=201)
def create_address(
    payload: DeliveryAddressCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).create_address(membership.organization_id, user.user_id, membership.role, payload)


@router.post("/marketplace/checkout", status_code=201)
def checkout(
    payload: CheckoutRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).checkout(membership.organization_id, user.user_id, user.email or "", membership.role, payload)


@router.post("/marketplace/rfq", status_code=201)
def submit_marketplace_rfq(
    payload: MarketplaceRfqCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return MarketplaceService(supabase).submit_marketplace_rfq(membership.organization_id, user.user_id, membership.role, payload)
