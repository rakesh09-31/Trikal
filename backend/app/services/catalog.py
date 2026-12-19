"""Service layer for Phase B: Product Catalog, Services, Warehouses & Inventory."""

import logging
import re
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.catalog import (
    CategoryCreate,
    CategoryResponse,
    InventoryBalanceResponse,
    InventoryMovementResponse,
    InventorySummaryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    ServiceCreate,
    ServiceResponse,
    ServiceUpdate,
    StockAdjustRequest,
    StockOpRequest,
    StockTransferRequest,
    WarehouseCreate,
    WarehouseResponse,
    WarehouseUpdate,
)

logger = logging.getLogger("tracex.catalog")

WRITE_ROLES = {
    "owner",
    "admin",
    "operations_manager",
    "warehouse_manager",
    "production_manager",
    "procurement_manager",
    "sales_manager",
}


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-") or "category"


def _check_write_permission(role: str) -> None:
    if role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewers cannot modify catalog or inventory records.",
        )


class CatalogInventoryService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _org_names(self) -> dict[str, tuple[str, str]]:
        profiles = self._supabase.table("business_profiles").select(
            "organization_id, company_name, verification_status"
        ).execute()
        mapping: dict[str, tuple[str, str]] = {
            str(p["organization_id"]): (str(p["company_name"]), str(p.get("verification_status") or "unverified"))
            for p in (profiles.data or [])
        }
        orgs = self._supabase.table("organizations").select("id, name").execute()
        for o in orgs.data or []:
            oid = str(o["id"])
            if oid not in mapping:
                mapping[oid] = (str(o["name"]), "unverified")
        return mapping

    def _to_product(self, row: dict[str, Any], org_map: dict[str, tuple[str, str]]) -> ProductResponse:
        oid = str(row["organization_id"])
        cname, vstat = org_map.get(oid, (oid[:8], "unverified"))
        return ProductResponse(
            id=str(row["id"]),
            organization_id=oid,
            company_name=cname,
            verification_status=vstat,
            category_id=str(row["category_id"]) if row.get("category_id") else None,
            sku=str(row["sku"]),
            name=str(row["name"]),
            description=row.get("description"),
            industry=row.get("industry"),
            manufacturer=row.get("manufacturer"),
            brand=row.get("brand"),
            specifications=dict(row.get("specifications") or {}),
            unit=str(row.get("unit") or "pcs"),
            minimum_order_quantity=float(row.get("minimum_order_quantity") or 0),
            available_quantity=float(row.get("available_quantity") or 0),
            price=float(row["price"]) if row.get("price") is not None else None,
            currency=str(row.get("currency") or "INR"),
            tax_rate=float(row.get("tax_rate") or 0),
            lead_time_days=row.get("lead_time_days"),
            delivery_locations=list(row.get("delivery_locations") or []),
            image_urls=list(row.get("image_urls") or []),
            status=str(row.get("status") or "draft"),  # type: ignore[arg-type]
            created_at=str(row["created_at"]) if row.get("created_at") else None,
            updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
        )

    # ---------- Categories ----------
    def list_categories(self, industry: str | None = None) -> list[CategoryResponse]:
        res = self._supabase.table("product_categories").select("*").execute()
        rows = list(res.data or [])
        if industry:
            rows = [r for r in rows if str(r.get("industry") or "").lower() == industry.lower()]
        return [
            CategoryResponse(
                id=str(r["id"]),
                parent_id=str(r["parent_id"]) if r.get("parent_id") else None,
                industry=r.get("industry"),
                name=str(r["name"]),
                slug=str(r["slug"]),
            )
            for r in rows
        ]

    def create_category(self, payload: CategoryCreate) -> CategoryResponse:
        slug = _slugify(payload.name)
        res = (
            self._supabase.table("product_categories")
            .insert({"name": payload.name.strip(), "industry": payload.industry, "parent_id": payload.parent_id, "slug": slug})
            .execute()
        )
        r = res.data[0]
        return CategoryResponse(
            id=str(r["id"]),
            parent_id=str(r["parent_id"]) if r.get("parent_id") else None,
            industry=r.get("industry"),
            name=str(r["name"]),
            slug=str(r["slug"]),
        )

    # ---------- Products ----------
    def list_products(
        self,
        org_id: str,
        mine_only: bool = False,
        search: str | None = None,
        industry: str | None = None,
        category_id: str | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
    ) -> list[ProductResponse]:
        res = self._supabase.table("products").select("*").execute()
        rows = list(res.data or [])
        if mine_only:
            rows = [r for r in rows if str(r["organization_id"]) == org_id]
        else:
            rows = [
                r for r in rows
                if str(r.get("status")) == "published" or str(r["organization_id"]) == org_id
            ]
        if industry:
            rows = [r for r in rows if str(r.get("industry") or "").lower() == industry.lower()]
        if category_id:
            rows = [r for r in rows if str(r.get("category_id") or "") == category_id]
        if min_price is not None:
            rows = [r for r in rows if r.get("price") is not None and float(r["price"]) >= min_price]
        if max_price is not None:
            rows = [r for r in rows if r.get("price") is not None and float(r["price"]) <= max_price]
        if search and search.strip():
            needle = search.strip().lower()
            rows = [
                r for r in rows
                if needle in str(r.get("name") or "").lower()
                or needle in str(r.get("sku") or "").lower()
                or needle in str(r.get("manufacturer") or "").lower()
                or needle in str(r.get("description") or "").lower()
            ]
        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        org_map = self._org_names()
        return [self._to_product(r, org_map) for r in rows]

    def get_product(self, org_id: str, product_id: str) -> ProductResponse:
        res = self._supabase.table("products").select("*").eq("id", product_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
        row = res.data[0]
        if str(row["organization_id"]) != org_id and str(row.get("status")) != "published":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
        return self._to_product(row, self._org_names())

    def create_product(self, org_id: str, actor_id: str, actor_role: str, payload: ProductCreate) -> ProductResponse:
        _check_write_permission(actor_role)
        dup = (
            self._supabase.table("products")
            .select("id")
            .eq("organization_id", org_id)
            .eq("sku", payload.sku.strip())
            .execute()
        )
        if dup.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"SKU '{payload.sku}' already exists in your organization.",
            )
        data = payload.model_dump()
        data["sku"] = payload.sku.strip()
        data["currency"] = payload.currency.upper()
        data["organization_id"] = org_id
        data["created_by"] = actor_id
        res = self._supabase.table("products").insert(data).execute()
        return self._to_product(res.data[0], self._org_names())

    def update_product(self, org_id: str, actor_role: str, product_id: str, payload: ProductUpdate) -> ProductResponse:
        _check_write_permission(actor_role)
        existing_res = (
            self._supabase.table("products")
            .select("*")
            .eq("id", product_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not existing_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found in this organization.")
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            self._supabase.table("products").update(updates).eq("id", product_id).eq("organization_id", org_id).execute()
        return self.get_product(org_id, product_id)

    def archive_product(self, org_id: str, actor_role: str, product_id: str) -> ProductResponse:
        return self.update_product(org_id, actor_role, product_id, ProductUpdate(status="archived"))

    # ---------- Services ----------
    def list_services(self, org_id: str, search: str | None = None, industry: str | None = None, mine_only: bool = False) -> list[ServiceResponse]:
        res = self._supabase.table("services").select("*").execute()
        rows = list(res.data or [])
        if mine_only:
            rows = [r for r in rows if str(r["organization_id"]) == org_id]
        else:
            rows = [r for r in rows if str(r.get("status")) == "published" or str(r["organization_id"]) == org_id]
        if industry:
            rows = [r for r in rows if str(r.get("industry") or "").lower() == industry.lower()]
        if search and search.strip():
            needle = search.strip().lower()
            rows = [
                r for r in rows
                if needle in str(r.get("name") or "").lower()
                or needle in str(r.get("service_category") or "").lower()
                or needle in str(r.get("description") or "").lower()
            ]
        org_map = self._org_names()
        return [
            ServiceResponse(
                id=str(r["id"]),
                organization_id=str(r["organization_id"]),
                company_name=org_map.get(str(r["organization_id"]), ("", ""))[0],
                name=str(r["name"]),
                description=r.get("description"),
                service_category=r.get("service_category"),
                industry=r.get("industry"),
                pricing_model=str(r.get("pricing_model") or "custom_quote"),  # type: ignore[arg-type]
                starting_price=float(r["starting_price"]) if r.get("starting_price") is not None else None,
                currency=str(r.get("currency") or "INR"),
                coverage_area=r.get("coverage_area"),
                delivery_timeline=r.get("delivery_timeline"),
                specifications=r.get("specifications"),
                image_urls=list(r.get("image_urls") or []),
                status=str(r.get("status") or "draft"),  # type: ignore[arg-type]
                created_at=str(r["created_at"]) if r.get("created_at") else None,
            )
            for r in rows
        ]

    def create_service(self, org_id: str, actor_id: str, actor_role: str, payload: ServiceCreate) -> ServiceResponse:
        _check_write_permission(actor_role)
        data = payload.model_dump()
        data["organization_id"] = org_id
        data["created_by"] = actor_id
        res = self._supabase.table("services").insert(data).execute()
        r = res.data[0]
        return ServiceResponse(
            id=str(r["id"]),
            organization_id=org_id,
            name=str(r["name"]),
            description=r.get("description"),
            service_category=r.get("service_category"),
            industry=r.get("industry"),
            pricing_model=str(r.get("pricing_model") or "custom_quote"),  # type: ignore[arg-type]
            starting_price=float(r["starting_price"]) if r.get("starting_price") is not None else None,
            currency=str(r.get("currency") or "INR"),
            coverage_area=r.get("coverage_area"),
            delivery_timeline=r.get("delivery_timeline"),
            specifications=r.get("specifications"),
            image_urls=list(r.get("image_urls") or []),
            status=str(r.get("status") or "draft"),  # type: ignore[arg-type]
            created_at=str(r["created_at"]) if r.get("created_at") else None,
        )

    def update_service(self, org_id: str, actor_role: str, service_id: str, payload: ServiceUpdate) -> ServiceResponse:
        _check_write_permission(actor_role)
        ex = self._supabase.table("services").select("*").eq("id", service_id).eq("organization_id", org_id).execute()
        if not ex.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found in this organization.")
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            self._supabase.table("services").update(updates).eq("id", service_id).eq("organization_id", org_id).execute()
        return next(s for s in self.list_services(org_id, mine_only=True) if s.id == service_id)

    def archive_service(self, org_id: str, actor_role: str, service_id: str) -> ServiceResponse:
        return self.update_service(org_id, actor_role, service_id, ServiceUpdate(status="archived"))

    # ---------- Warehouses ----------
    def list_warehouses(self, org_id: str) -> list[WarehouseResponse]:
        res = self._supabase.table("warehouses").select("*").eq("organization_id", org_id).execute()
        return [
            WarehouseResponse(
                id=str(r["id"]),
                organization_id=str(r["organization_id"]),
                code=str(r["code"]),
                name=str(r["name"]),
                address=r.get("address"),
                city=r.get("city"),
                state=r.get("state"),
                is_active=bool(r.get("is_active", True)),
            )
            for r in (res.data or [])
        ]

    def create_warehouse(self, org_id: str, actor_role: str, payload: WarehouseCreate) -> WarehouseResponse:
        _check_write_permission(actor_role)
        data = payload.model_dump()
        data["organization_id"] = org_id
        data["is_active"] = True
        res = self._supabase.table("warehouses").insert(data).execute()
        r = res.data[0]
        return WarehouseResponse(
            id=str(r["id"]),
            organization_id=org_id,
            code=str(r["code"]),
            name=str(r["name"]),
            address=r.get("address"),
            city=r.get("city"),
            state=r.get("state"),
            is_active=True,
        )

    def update_warehouse(self, org_id: str, actor_role: str, warehouse_id: str, payload: WarehouseUpdate) -> WarehouseResponse:
        _check_write_permission(actor_role)
        ex = self._supabase.table("warehouses").select("*").eq("id", warehouse_id).eq("organization_id", org_id).execute()
        if not ex.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Warehouse not found.")
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            self._supabase.table("warehouses").update(updates).eq("id", warehouse_id).eq("organization_id", org_id).execute()
        return next(w for w in self.list_warehouses(org_id) if w.id == warehouse_id)

    # ---------- Inventory Transactions (Strict Non-Negative + Movement Audit Trail) ----------
    def _ensure_balance(self, org_id: str, product_id: str, warehouse_id: str) -> dict[str, Any]:
        # Validate both belong to this organization
        p = self._supabase.table("products").select("id").eq("id", product_id).eq("organization_id", org_id).execute()
        if not p.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found in this organization.")
        w = self._supabase.table("warehouses").select("id").eq("id", warehouse_id).eq("organization_id", org_id).execute()
        if not w.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Warehouse not found in this organization.")

        b = (
            self._supabase.table("inventory_balances")
            .select("*")
            .eq("organization_id", org_id)
            .eq("product_id", product_id)
            .eq("warehouse_id", warehouse_id)
            .execute()
        )
        if b.data:
            return b.data[0]
        created = (
            self._supabase.table("inventory_balances")
            .insert(
                {
                    "organization_id": org_id,
                    "product_id": product_id,
                    "warehouse_id": warehouse_id,
                    "available_qty": 0,
                    "reserved_qty": 0,
                    "damaged_qty": 0,
                    "in_transit_qty": 0,
                    "reorder_threshold": 0,
                }
            )
            .execute()
        )
        return created.data[0]

    def _record_movement(
        self,
        org_id: str,
        product_id: str,
        warehouse_id: str,
        movement_type: str,
        qty: float,
        prev_avail: float,
        new_avail: float,
        actor_id: str,
        note: str | None = None,
        target_wh_id: str | None = None,
    ) -> None:
        self._supabase.table("inventory_movements").insert(
            {
                "organization_id": org_id,
                "product_id": product_id,
                "warehouse_id": warehouse_id,
                "target_warehouse_id": target_wh_id,
                "movement_type": movement_type,
                "quantity": qty,
                "previous_available": prev_avail,
                "new_available": new_avail,
                "reference_note": note,
                "actor_id": actor_id,
            }
        ).execute()

    def _sync_product_total(self, org_id: str, product_id: str) -> None:
        b = (
            self._supabase.table("inventory_balances")
            .select("available_qty")
            .eq("organization_id", org_id)
            .eq("product_id", product_id)
            .execute()
        )
        total = sum(float(r.get("available_qty") or 0) for r in (b.data or []))
        self._supabase.table("products").update({"available_quantity": total}).eq("id", product_id).eq(
            "organization_id", org_id
        ).execute()

    def receive_stock(self, org_id: str, actor_id: str, actor_role: str, req: StockOpRequest) -> dict[str, Any]:
        _check_write_permission(actor_role)
        bal = self._ensure_balance(org_id, req.product_id, req.warehouse_id)
        prev = float(bal.get("available_qty") or 0)
        nxt = prev + req.quantity
        self._supabase.table("inventory_balances").update({"available_qty": nxt}).eq("id", bal["id"]).execute()
        self._record_movement(org_id, req.product_id, req.warehouse_id, "receive", req.quantity, prev, nxt, actor_id, req.reference_note)
        self._sync_product_total(org_id, req.product_id)
        return {"available_qty": nxt, "previous_available": prev}

    def dispatch_stock(self, org_id: str, actor_id: str, actor_role: str, req: StockOpRequest) -> dict[str, Any]:
        _check_write_permission(actor_role)
        bal = self._ensure_balance(org_id, req.product_id, req.warehouse_id)
        prev = float(bal.get("available_qty") or 0)
        if req.quantity > prev:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock: available {prev}, requested dispatch {req.quantity}.",
            )
        nxt = prev - req.quantity
        self._supabase.table("inventory_balances").update({"available_qty": nxt}).eq("id", bal["id"]).execute()
        self._record_movement(org_id, req.product_id, req.warehouse_id, "dispatch", req.quantity, prev, nxt, actor_id, req.reference_note)
        self._sync_product_total(org_id, req.product_id)
        return {"available_qty": nxt, "previous_available": prev}

    def reserve_stock(self, org_id: str, actor_id: str, actor_role: str, req: StockOpRequest) -> dict[str, Any]:
        _check_write_permission(actor_role)
        bal = self._ensure_balance(org_id, req.product_id, req.warehouse_id)
        prev_avail = float(bal.get("available_qty") or 0)
        prev_res = float(bal.get("reserved_qty") or 0)
        if req.quantity > prev_avail:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reserve {req.quantity}: only {prev_avail} available.",
            )
        new_avail = prev_avail - req.quantity
        new_res = prev_res + req.quantity
        self._supabase.table("inventory_balances").update({"available_qty": new_avail, "reserved_qty": new_res}).eq("id", bal["id"]).execute()
        self._record_movement(org_id, req.product_id, req.warehouse_id, "reserve", req.quantity, prev_avail, new_avail, actor_id, req.reference_note)
        self._sync_product_total(org_id, req.product_id)
        return {"available_qty": new_avail, "reserved_qty": new_res}

    def release_stock(self, org_id: str, actor_id: str, actor_role: str, req: StockOpRequest) -> dict[str, Any]:
        _check_write_permission(actor_role)
        bal = self._ensure_balance(org_id, req.product_id, req.warehouse_id)
        prev_avail = float(bal.get("available_qty") or 0)
        prev_res = float(bal.get("reserved_qty") or 0)
        if req.quantity > prev_res:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot release {req.quantity}: only {prev_res} reserved.",
            )
        new_avail = prev_avail + req.quantity
        new_res = prev_res - req.quantity
        self._supabase.table("inventory_balances").update({"available_qty": new_avail, "reserved_qty": new_res}).eq("id", bal["id"]).execute()
        self._record_movement(org_id, req.product_id, req.warehouse_id, "release", req.quantity, prev_avail, new_avail, actor_id, req.reference_note)
        self._sync_product_total(org_id, req.product_id)
        return {"available_qty": new_avail, "reserved_qty": new_res}

    def transfer_stock(self, org_id: str, actor_id: str, actor_role: str, req: StockTransferRequest) -> dict[str, Any]:
        _check_write_permission(actor_role)
        if req.source_warehouse_id == req.target_warehouse_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Source and target warehouses must differ.")
        src = self._ensure_balance(org_id, req.product_id, req.source_warehouse_id)
        dst = self._ensure_balance(org_id, req.product_id, req.target_warehouse_id)
        src_prev = float(src.get("available_qty") or 0)
        if req.quantity > src_prev:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient source stock: available {src_prev}, requested {req.quantity}.",
            )
        dst_prev = float(dst.get("available_qty") or 0)
        self._supabase.table("inventory_balances").update({"available_qty": src_prev - req.quantity}).eq("id", src["id"]).execute()
        self._supabase.table("inventory_balances").update({"available_qty": dst_prev + req.quantity}).eq("id", dst["id"]).execute()
        self._record_movement(org_id, req.product_id, req.source_warehouse_id, "transfer_out", req.quantity, src_prev, src_prev - req.quantity, actor_id, req.reference_note, req.target_warehouse_id)
        self._record_movement(org_id, req.product_id, req.target_warehouse_id, "transfer_in", req.quantity, dst_prev, dst_prev + req.quantity, actor_id, req.reference_note, req.source_warehouse_id)
        return {"source_available": src_prev - req.quantity, "target_available": dst_prev + req.quantity}

    def adjust_stock(self, org_id: str, actor_id: str, actor_role: str, req: StockAdjustRequest) -> dict[str, Any]:
        _check_write_permission(actor_role)
        bal = self._ensure_balance(org_id, req.product_id, req.warehouse_id)
        prev = float(bal.get("available_qty") or 0)
        delta = req.new_available_qty - prev
        self._supabase.table("inventory_balances").update({"available_qty": req.new_available_qty}).eq("id", bal["id"]).execute()
        self._record_movement(org_id, req.product_id, req.warehouse_id, "adjust", delta, prev, req.new_available_qty, actor_id, req.reference_note)
        self._sync_product_total(org_id, req.product_id)
        return {"available_qty": req.new_available_qty, "previous_available": prev}

    def list_inventory(self, org_id: str) -> list[InventoryBalanceResponse]:
        b_res = self._supabase.table("inventory_balances").select("*").eq("organization_id", org_id).execute()
        p_res = self._supabase.table("products").select("id, name, sku").eq("organization_id", org_id).execute()
        w_res = self._supabase.table("warehouses").select("id, name").eq("organization_id", org_id).execute()
        prods = {str(p["id"]): p for p in (p_res.data or [])}
        whs = {str(w["id"]): w for w in (w_res.data or [])}
        return [
            InventoryBalanceResponse(
                id=str(r["id"]),
                product_id=str(r["product_id"]),
                product_name=str(prods.get(str(r["product_id"]), {}).get("name") or "Product"),
                product_sku=str(prods.get(str(r["product_id"]), {}).get("sku") or "—"),
                warehouse_id=str(r["warehouse_id"]),
                warehouse_name=str(whs.get(str(r["warehouse_id"]), {}).get("name") or "Warehouse"),
                available_qty=float(r.get("available_qty") or 0),
                reserved_qty=float(r.get("reserved_qty") or 0),
                damaged_qty=float(r.get("damaged_qty") or 0),
                in_transit_qty=float(r.get("in_transit_qty") or 0),
                reorder_threshold=float(r.get("reorder_threshold") or 0),
            )
            for r in (b_res.data or [])
        ]

    def get_inventory_summary(self, org_id: str) -> InventorySummaryResponse:
        balances = self.list_inventory(org_id)
        whs = self.list_warehouses(org_id)
        return InventorySummaryResponse(
            total_skus=len({b.product_id for b in balances}),
            total_warehouses=len(whs),
            total_available_qty=sum(b.available_qty for b in balances),
            total_reserved_qty=sum(b.reserved_qty for b in balances),
            total_damaged_qty=sum(b.damaged_qty for b in balances),
            low_stock_items=sum(1 for b in balances if b.reorder_threshold > 0 and b.available_qty <= b.reorder_threshold),
        )

    def list_movements(self, org_id: str) -> list[InventoryMovementResponse]:
        m_res = self._supabase.table("inventory_movements").select("*").eq("organization_id", org_id).execute()
        p_res = self._supabase.table("products").select("id, name").eq("organization_id", org_id).execute()
        prods = {str(p["id"]): str(p["name"]) for p in (p_res.data or [])}
        rows = sorted(list(m_res.data or []), key=lambda r: str(r.get("created_at") or ""), reverse=True)
        return [
            InventoryMovementResponse(
                id=str(r["id"]),
                product_id=str(r["product_id"]),
                product_name=prods.get(str(r["product_id"])),
                warehouse_id=str(r["warehouse_id"]),
                target_warehouse_id=str(r["target_warehouse_id"]) if r.get("target_warehouse_id") else None,
                movement_type=str(r["movement_type"]),
                quantity=float(r["quantity"]),
                previous_available=float(r["previous_available"]),
                new_available=float(r["new_available"]),
                reference_note=r.get("reference_note"),
                actor_id=str(r["actor_id"]),
                created_at=str(r["created_at"]) if r.get("created_at") else None,
            )
            for r in rows
        ]
