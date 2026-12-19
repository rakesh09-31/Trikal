"""Service layer for Platform Admin Marketplace, Company, Image & Analytics Management."""

from datetime import datetime, timezone
import logging
import uuid
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.admin_marketplace import (
    AdminCompanyStatusUpdate,
    AdminProductCreate,
    AdminProductUpdate,
)

logger = logging.getLogger("tracex.admin_marketplace")

PRODUCT_IMAGE_BUCKET = "tracex-product-images"
ALLOWED_IMAGE_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/svg+xml": "svg",
}


class AdminMarketplaceService:
    """Privileged platform-admin operations with full audit logging."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _audit(
        self,
        organization_id: str,
        actor_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        try:
            self._supabase.table("audit_logs").insert(
                {
                    "organization_id": organization_id,
                    "actor_id": actor_id,
                    "action": action,
                    "details": {"entity_type": entity_type, "entity_id": entity_id, **(metadata or {})},
                }
            ).execute()
        except Exception as exc:
            logger.warning("Audit log insert failed: %s", exc)

    # ---------- Analytics ----------
    def get_analytics(self) -> dict[str, Any]:
        orgs = self._supabase.table("organizations").select("id, name, is_active, is_demo, created_at").execute().data or []
        prods = self._supabase.table("products").select("id, name, category_id, industry, status, price, available_quantity, organization_id, image_urls, is_demo, created_at").execute().data or []
        cats = self._supabase.table("product_categories").select("id, name").execute().data or []
        pos = self._supabase.table("purchase_orders").select("id, is_demo").execute().data or []
        rfqs = self._supabase.table("rfqs").select("id, is_demo").execute().data or []

        cat_map = {str(c["id"]): str(c["name"]) for c in cats}
        org_map = {str(o["id"]): str(o["name"]) for o in orgs}

        active_prods = [p for p in prods if str(p.get("status")) == "published"]
        by_cat: dict[str, int] = {}
        for p in prods:
            cname = cat_map.get(str(p.get("category_id") or "")) or str(p.get("industry") or "Uncategorized")
            by_cat[cname] = by_cat.get(cname, 0) + 1

        recent_prods = sorted(prods, key=lambda r: str(r.get("created_at") or ""), reverse=True)[:8]
        recent_enriched = [
            {
                "id": p["id"],
                "name": p["name"],
                "company_name": org_map.get(str(p["organization_id"]), "Unknown"),
                "category": cat_map.get(str(p.get("category_id") or "")) or p.get("industry") or "Industrial",
                "price": p.get("price"),
                "status": p.get("status"),
                "created_at": p.get("created_at"),
            }
            for p in recent_prods
        ]

        return {
            "total_companies": len(orgs),
            "active_companies": sum(1 for o in orgs if o.get("is_active", True) is not False),
            "demo_companies": sum(1 for o in orgs if o.get("is_demo")),
            "total_products": len(prods),
            "total_active_products": len(active_prods),
            "products_by_category": [
                {"category": k, "count": v}
                for k, v in sorted(by_cat.items(), key=lambda kv: (-kv[1], kv[0]))
            ],
            "total_demo_orders": len(pos),
            "total_rfqs": len(rfqs),
            "recently_added_products": recent_enriched,
        }

    # ---------- Product Management ----------
    def list_products(
        self,
        search: str | None = None,
        category: str | None = None,
        organization_id: str | None = None,
        status_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        prods = self._supabase.table("products").select("*").order("created_at", desc=True).execute().data or []
        orgs = self._supabase.table("organizations").select("id, name, is_active, is_demo").execute().data or []
        cats = self._supabase.table("product_categories").select("id, name").execute().data or []

        org_map = {str(o["id"]): o for o in orgs}
        cat_map = {str(c["id"]): str(c["name"]) for c in cats}

        result: list[dict[str, Any]] = []
        for p in prods:
            cat_name = cat_map.get(str(p.get("category_id") or "")) or str(p.get("industry") or "Industrial")
            org_info = org_map.get(str(p.get("organization_id")), {})
            if organization_id and str(p.get("organization_id")) != organization_id:
                continue
            if status_filter and str(p.get("status")) != status_filter:
                continue
            if category and cat_name.lower() != category.lower() and str(p.get("industry") or "").lower() != category.lower():
                continue
            if search:
                q = search.strip().lower()
                if (
                    q not in str(p.get("name") or "").lower()
                    and q not in str(p.get("sku") or "").lower()
                    and q not in str(org_info.get("name") or "").lower()
                ):
                    continue
            result.append(
                {
                    **p,
                    "company_name": org_info.get("name", "Unknown"),
                    "company_active": org_info.get("is_active", True),
                    "category_name": cat_name,
                }
            )
        return result

    def create_product(self, payload: AdminProductCreate, actor_id: str) -> dict[str, Any]:
        org_rows = self._supabase.table("organizations").select("id").eq("id", payload.organization_id).execute().data or []
        if not org_rows:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target organization not found.")

        data = payload.model_dump()
        data["created_by"] = actor_id
        res = self._supabase.table("products").insert(data).execute()
        created = res.data[0]

        # Ensure stock is also reflected in default warehouse if available_quantity > 0
        if float(payload.available_quantity) > 0:
            whs = self._supabase.table("warehouses").select("id").eq("organization_id", payload.organization_id).limit(1).execute().data or []
            if whs:
                wh_id = str(whs[0]["id"])
                self._supabase.table("inventory_balances").upsert(
                    {
                        "organization_id": payload.organization_id,
                        "product_id": str(created["id"]),
                        "warehouse_id": wh_id,
                        "available_qty": float(payload.available_quantity),
                        "reserved_qty": 0,
                    },
                    on_conflict="organization_id,product_id,warehouse_id",
                ).execute()

        self._audit(
            organization_id=payload.organization_id,
            actor_id=actor_id,
            action="admin.product.create",
            entity_type="product",
            entity_id=str(created["id"]),
            metadata={"sku": payload.sku, "name": payload.name, "price": payload.price},
        )
        return created

    def update_product(self, product_id: str, payload: AdminProductUpdate, actor_id: str) -> dict[str, Any]:
        existing = self._supabase.table("products").select("*").eq("id", product_id).execute().data or []
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
        prod = existing[0]
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return prod

        res = self._supabase.table("products").update(updates).eq("id", product_id).execute()
        updated = res.data[0]

        if "available_quantity" in updates and updates["available_quantity"] is not None:
            whs = self._supabase.table("warehouses").select("id").eq("organization_id", str(prod["organization_id"])).limit(1).execute().data or []
            if whs:
                wh_id = str(whs[0]["id"])
                self._supabase.table("inventory_balances").upsert(
                    {
                        "organization_id": str(prod["organization_id"]),
                        "product_id": product_id,
                        "warehouse_id": wh_id,
                        "available_qty": float(updates["available_quantity"]),
                        "reserved_qty": 0,
                    },
                    on_conflict="organization_id,product_id,warehouse_id",
                ).execute()

        self._audit(
            organization_id=str(prod["organization_id"]),
            actor_id=actor_id,
            action="admin.product.update",
            entity_type="product",
            entity_id=product_id,
            metadata={"updated_fields": list(updates.keys())},
        )
        return updated

    def delete_product(self, product_id: str, actor_id: str) -> dict[str, Any]:
        existing = self._supabase.table("products").select("*").eq("id", product_id).execute().data or []
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
        prod = existing[0]
        # Safe soft-archive if referenced by carts/orders, or delete if unreferenced
        try:
            self._supabase.table("products").delete().eq("id", product_id).execute()
            mode = "deleted"
        except Exception:
            self._supabase.table("products").update({"status": "archived"}).eq("id", product_id).execute()
            mode = "archived"

        self._audit(
            organization_id=str(prod["organization_id"]),
            actor_id=actor_id,
            action=f"admin.product.{mode}",
            entity_type="product",
            entity_id=product_id,
            metadata={"sku": prod.get("sku"), "name": prod.get("name")},
        )
        return {"id": product_id, "result": mode}

    def upload_product_image(
        self,
        supabase_url: str,
        filename: str,
        content_type: str,
        data: bytes,
    ) -> dict[str, str]:
        ext = ALLOWED_IMAGE_TYPES.get(content_type.lower())
        if not ext:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image type. Allowed: PNG, JPEG, WebP, SVG.",
            )
        if len(data) > 5 * 1024 * 1024:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image exceeds 5 MB limit.")

        safe_name = f"admin/{datetime.now(timezone.utc).strftime('%Y%m%d')}_{uuid.uuid4().hex[:10]}.{ext}"
        self._supabase.storage.from_(PRODUCT_IMAGE_BUCKET).upload(
            safe_name,
            data,
            {"content-type": content_type, "upsert": "true"},
        )
        public_url = f"{supabase_url.rstrip('/')}/storage/v1/object/public/{PRODUCT_IMAGE_BUCKET}/{safe_name}"
        return {"path": safe_name, "public_url": public_url}

    # ---------- Company Management ----------
    def list_companies(self, industry: str | None = None, search: str | None = None) -> list[dict[str, Any]]:
        orgs = self._supabase.table("organizations").select("*").order("created_at", desc=True).execute().data or []
        profiles = self._supabase.table("business_profiles").select("*").execute().data or []
        prods = self._supabase.table("products").select("id, organization_id, status").execute().data or []
        pos = self._supabase.table("purchase_orders").select("id, buyer_org_id, supplier_org_id").execute().data or []

        prof_map = {str(p["organization_id"]): p for p in profiles}
        prod_counts: dict[str, int] = {}
        active_prod_counts: dict[str, int] = {}
        for p in prods:
            oid = str(p["organization_id"])
            prod_counts[oid] = prod_counts.get(oid, 0) + 1
            if p.get("status") == "published":
                active_prod_counts[oid] = active_prod_counts.get(oid, 0) + 1

        order_counts: dict[str, int] = {}
        for o in pos:
            for k in ("buyer_org_id", "supplier_org_id"):
                oid = str(o.get(k) or "")
                if oid:
                    order_counts[oid] = order_counts.get(oid, 0) + 1

        result: list[dict[str, Any]] = []
        for org in orgs:
            oid = str(org["id"])
            prof = prof_map.get(oid, {})
            ind = prof.get("industry") or prof.get("business_category") or "Industrial"
            if industry and str(ind).lower() != industry.lower():
                continue
            if search:
                q = search.strip().lower()
                if (
                    q not in str(org.get("name") or "").lower()
                    and q not in str(org.get("username") or "").lower()
                    and q not in str(ind).lower()
                ):
                    continue
            result.append(
                {
                    "id": oid,
                    "name": org.get("name"),
                    "username": org.get("username"),
                    "gstin": org.get("gstin"),
                    "is_demo": bool(org.get("is_demo")),
                    "is_active": org.get("is_active", True) is not False,
                    "industry": ind,
                    "verification_status": prof.get("verification_status", "unverified"),
                    "city": prof.get("city"),
                    "state": prof.get("state"),
                    "contact_email": prof.get("contact_email"),
                    "contact_phone": prof.get("contact_phone"),
                    "logo_url": prof.get("logo_url"),
                    "product_count": prod_counts.get(oid, 0),
                    "active_product_count": active_prod_counts.get(oid, 0),
                    "order_activity_count": order_counts.get(oid, 0),
                    "created_at": org.get("created_at"),
                }
            )
        return result

    def set_company_status(self, organization_id: str, payload: AdminCompanyStatusUpdate, actor_id: str) -> dict[str, Any]:
        orgs = self._supabase.table("organizations").select("*").eq("id", organization_id).execute().data or []
        if not orgs:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")

        self._supabase.table("organizations").update({"is_active": payload.is_active}).eq("id", organization_id).execute()
        self._supabase.table("business_profiles").update({"is_discoverable": payload.is_active}).eq("organization_id", organization_id).execute()

        self._audit(
            organization_id=organization_id,
            actor_id=actor_id,
            action="admin.company.status_change",
            entity_type="organization",
            entity_id=organization_id,
            metadata={"is_active": payload.is_active, "reason": payload.reason},
        )
        return {"id": organization_id, "is_active": payload.is_active}
