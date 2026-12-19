"""Backend-verified platform administration for marketplace products and companies."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    get_supabase_admin,
    require_platform_admin,
)

router = APIRouter(tags=["admin"], prefix="/admin")


def _audit(supabase: Client, actor_id: str, action: str, entity_type: str, entity_id: str | None,
           before: dict[str, Any] | None = None, after: dict[str, Any] | None = None,
           organization_id: str | None = None) -> None:
    try:
        supabase.table("marketplace_audit_log").insert({
            "actor_id": actor_id,
            "organization_id": organization_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "before_data": before,
            "after_data": after,
        }).execute()
    except Exception:
        # Audit failure must not change the safety outcome of the administrator action.
        pass


@router.get("/check")
def admin_check(user: AuthenticatedUser = Depends(require_platform_admin)) -> dict:
    return {"is_admin": True, "user_id": user.user_id, "email": user.email}


@router.get("/dashboard")
def admin_dashboard(
    _admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    orgs = supabase.table("organizations").select("id,is_active,demo_key").execute().data or []
    products = supabase.table("products").select("id,status,industry,category_id,created_at").execute().data or []
    orders = supabase.table("purchase_orders").select("id").execute().data or []
    rfqs = supabase.table("rfqs").select("id").execute().data or []
    categories: dict[str, int] = {}
    for product in products:
        category = str(product.get("industry") or "Uncategorized")
        categories[category] = categories.get(category, 0) + 1
    recent = sorted(products, key=lambda row: str(row.get("created_at") or ""), reverse=True)[:10]
    return {
        "total_companies": len(orgs),
        "active_companies": sum(1 for org in orgs if org.get("is_active", True)),
        "total_products": len(products),
        "active_products": sum(1 for product in products if product.get("status") == "published"),
        "products_by_category": categories,
        "total_demo_orders": len(orders),
        "total_rfqs": len(rfqs),
        "recently_added_products": recent,
    }


@router.get("/companies")
def admin_companies(
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    orgs = supabase.table("organizations").select("id,name,gstin,address,is_active,demo_key,created_at").execute().data or []
    profiles = supabase.table("business_profiles").select("*").execute().data or []
    profile_by_org = {str(row["organization_id"]): row for row in profiles}
    products = supabase.table("products").select("id,organization_id,status").execute().data or []
    product_counts: dict[str, int] = {}
    for product in products:
        oid = str(product["organization_id"])
        product_counts[oid] = product_counts.get(oid, 0) + 1
    result = []
    for org in orgs:
        oid = str(org["id"])
        profile = profile_by_org.get(oid, {})
        if industry and str(profile.get("industry") or "").lower() != industry.lower():
            continue
        if search and search.lower() not in str(org.get("name") or "").lower():
            continue
        result.append({
            **org,
            "profile": profile,
            "product_count": product_counts.get(oid, 0),
        })
    return result


@router.patch("/companies/{organization_id}")
def update_company(
    organization_id: str,
    payload: dict[str, Any],
    admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    before_rows = supabase.table("organizations").select("*").eq("id", organization_id).execute().data or []
    if not before_rows:
        return {"detail": "Company not found"} 
    allowed = {key: payload[key] for key in ("is_active",) if key in payload}
    updated = supabase.table("organizations").update(allowed).eq("id", organization_id).execute().data or []
    after = updated[0] if updated else before_rows[0]
    _audit(supabase, admin.user_id, "update_company", "organization", organization_id, before_rows[0], after, organization_id)
    return after


@router.get("/products")
def admin_products(
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    company: str | None = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    rows = supabase.table("products").select("*").execute().data or []
    orgs = {str(row["id"]): str(row["name"]) for row in (supabase.table("organizations").select("id,name").execute().data or [])}
    result = []
    for row in rows:
        oid = str(row["organization_id"])
        if search and search.lower() not in str(row.get("name") or "").lower():
            continue
        if industry and str(row.get("industry") or "").lower() != industry.lower():
            continue
        if company and company not in (oid, orgs.get(oid, "")):
            continue
        result.append({**row, "company_name": orgs.get(oid)})
    return result


@router.patch("/products/{product_id}")
def update_product(
    product_id: str,
    payload: dict[str, Any],
    admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    before_rows = supabase.table("products").select("*").eq("id", product_id).execute().data or []
    if not before_rows:
        return {"detail": "Product not found"}
    before = before_rows[0]
    allowed_keys = {
        "name","description","category_id","industry","manufacturer","brand","specifications",
        "unit","minimum_order_quantity","available_quantity","price","currency","tax_rate",
        "lead_time_days","delivery_locations","image_urls","status","purchase_method","material_type",
    }
    updates = {key: payload[key] for key in allowed_keys if key in payload}
    updated = supabase.table("products").update(updates).eq("id", product_id).execute().data or []
    after = updated[0] if updated else before
    _audit(supabase, admin.user_id, "update_product", "product", product_id, before, after, str(before["organization_id"]))
    return after


@router.delete("/products/{product_id}")
def remove_product(
    product_id: str,
    admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    before_rows = supabase.table("products").select("*").eq("id", product_id).execute().data or []
    if not before_rows:
        return {"detail": "Product not found"}
    before = before_rows[0]
    updated = supabase.table("products").update({
        "status": "archived",
    }).eq("id", product_id).execute().data or []
    after = updated[0] if updated else {**before, "status": "archived"}
    _audit(supabase, admin.user_id, "archive_product", "product", product_id, before, after, str(before["organization_id"]))
    return after
