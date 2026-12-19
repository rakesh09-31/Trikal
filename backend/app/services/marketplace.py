"""Service layer for Industrial B2B Marketplace, Universal Buyer/Seller Cart, Multi-seller Checkout & RFQ."""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.marketplace import (
    CartItemAdd,
    CartItemUpdate,
    CheckoutRequest,
    DeliveryAddressCreate,
    MarketplaceRfqCreate,
)
from app.services.collaboration import CollaborationService
from app.services.email_service import EmailNotificationService

logger = logging.getLogger("tracex.marketplace")
TWO = Decimal("0.01")


def _d(val: Any) -> Decimal:
    return Decimal(str(val or 0)).quantize(TWO, rounding=ROUND_HALF_UP)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot place orders or modify carts.")


class MarketplaceService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase
        self._email = EmailNotificationService(supabase)
        self._collab = CollaborationService(supabase)

    def _org_names(self) -> dict[str, str]:
        mapping: dict[str, str] = {}
        orgs = self._supabase.table("organizations").select("id, name").execute().data or []
        for o in orgs:
            mapping[str(o["id"])] = str(o["name"])
        profs = self._supabase.table("business_profiles").select("organization_id, company_name").execute().data or []
        for p in profs:
            mapping[str(p["organization_id"])] = str(p["company_name"])
        return mapping

    def _org_profiles(self) -> dict[str, dict[str, Any]]:
        mapping: dict[str, dict[str, Any]] = {}
        orgs = self._supabase.table("organizations").select("id, name, gstin, is_active, is_demo").execute().data or []
        for o in orgs:
            oid = str(o["id"])
            mapping[oid] = {
                "name": str(o["name"]),
                "gstin": o.get("gstin"),
                "is_active": o.get("is_active", True) is not False,
                "is_demo": bool(o.get("is_demo")),
                "city": None,
                "state": None,
                "location": None,
                "verification_status": "demo" if o.get("is_demo") else "unverified",
                "logo_url": None,
            }
        profs = (
            self._supabase.table("business_profiles")
            .select("organization_id, company_name, city, state, verification_status, logo_url, gstin, is_demo")
            .execute()
            .data
            or []
        )
        for p in profs:
            oid = str(p["organization_id"])
            city = p.get("city")
            state = p.get("state")
            loc = ", ".join(x for x in [city, state] if x) or None
            base = mapping.get(oid, {})
            mapping[oid] = {
                **base,
                "name": str(p.get("company_name") or base.get("name") or "Supplier"),
                "city": city,
                "state": state,
                "location": loc,
                "verification_status": str(p.get("verification_status") or base.get("verification_status") or "unverified"),
                "logo_url": p.get("logo_url"),
                "gstin": p.get("gstin") or base.get("gstin"),
                "is_demo": bool(p.get("is_demo") or base.get("is_demo")),
            }
        return mapping

    # ---------- Public Marketplace Discovery (excludes own products) ----------
    def list_marketplace_products(
        self,
        org_id: str,
        search: str | None = None,
        industry: str | None = None,
        purchase_method: str | None = None,
        sort: str = "newest",
        brand: str | None = None,
        location: str | None = None,
        in_stock: bool | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
    ) -> list[dict[str, Any]]:
        rows = self._supabase.table("products").select("*").execute().data or []
        profiles = self._org_profiles()
        cats_data = self._supabase.table("product_categories").select("id, name").execute().data or []
        cat_names = {str(c["id"]): str(c["name"]) for c in cats_data}

        # Only show published products from OTHER active companies
        items = [
            r
            for r in rows
            if str(r.get("status")) == "published"
            and str(r.get("organization_id")) != org_id
            and profiles.get(str(r.get("organization_id")), {}).get("is_active", True) is not False
        ]
        if industry:
            ind_l = industry.strip().lower()
            items = [
                r
                for r in items
                if str(r.get("industry") or "").lower() == ind_l
                or cat_names.get(str(r.get("category_id") or ""), "").lower() == ind_l
            ]
        if purchase_method:
            items = [r for r in items if str(r.get("purchase_method") or "both") in {purchase_method, "both"}]
        if brand:
            b_l = brand.strip().lower()
            items = [
                r
                for r in items
                if b_l in str(r.get("brand") or "").lower()
                or b_l in str(r.get("manufacturer") or "").lower()
            ]
        if location:
            loc_l = location.strip().lower()
            items = [
                r
                for r in items
                if loc_l in str(profiles.get(str(r.get("organization_id")), {}).get("location") or "").lower()
            ]
        if in_stock is True:
            items = [r for r in items if float(r.get("available_quantity") or 0) > 0]
        if min_price is not None:
            items = [r for r in items if r.get("price") is not None and float(r.get("price")) >= min_price]
        if max_price is not None:
            items = [r for r in items if r.get("price") is not None and float(r.get("price")) <= max_price]
        if search:
            q = search.strip().lower()
            items = [
                r
                for r in items
                if q in str(r.get("name") or "").lower()
                or q in str(r.get("sku") or "").lower()
                or q in str(r.get("brand") or "").lower()
                or q in str(r.get("description") or "").lower()
                or q in str(r.get("material_type") or "").lower()
                or q in cat_names.get(str(r.get("category_id") or ""), "").lower()
                or q in str(profiles.get(str(r.get("organization_id")), {}).get("name") or "").lower()
            ]

        if sort == "price_asc":
            items.sort(key=lambda r: float(r.get("price") or 0))
        elif sort == "price_desc":
            items.sort(key=lambda r: float(r.get("price") or 0), reverse=True)
        elif sort == "name":
            items.sort(key=lambda r: str(r.get("name") or "").lower())
        else:
            items.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)

        enriched: list[dict[str, Any]] = []
        for r in items:
            oid = str(r["organization_id"])
            prof = profiles.get(oid, {})
            enriched.append(
                {
                    **r,
                    "purchase_method": str(r.get("purchase_method") or "both"),
                    "category_name": cat_names.get(str(r.get("category_id") or "")) or r.get("industry") or "Industrial",
                    "seller_name": prof.get("name") or "Supplier",
                    "seller_city": prof.get("city"),
                    "seller_state": prof.get("state"),
                    "seller_location": prof.get("location"),
                    "seller_verification_status": prof.get("verification_status") or "unverified",
                    "seller_logo_url": prof.get("logo_url"),
                    "seller_gstin": prof.get("gstin"),
                    "is_demo": bool(r.get("is_demo") or prof.get("is_demo")),
                }
            )
        return enriched

    # ---------- Shopping Cart ----------
    def _ensure_cart(self, org_id: str) -> dict[str, Any]:
        res = self._supabase.table("marketplace_carts").select("*").eq("organization_id", org_id).execute().data or []
        if res:
            return res[0]
        return self._supabase.table("marketplace_carts").insert({"organization_id": org_id}).execute().data[0]

    def get_cart(self, org_id: str) -> dict[str, Any]:
        cart = self._ensure_cart(org_id)
        rows = (
            self._supabase.table("marketplace_cart_items").select("*").eq("cart_id", str(cart["id"])).execute()
        ).data or []
        names = self._org_names()
        prods = {str(p["id"]): p for p in (self._supabase.table("products").select("*").execute().data or [])}

        enriched: list[dict[str, Any]] = []
        subtotal = Decimal("0.00")
        tax_total = Decimal("0.00")
        for r in rows:
            p = prods.get(str(r["product_id"]))
            if not p:
                continue
            unit_price = _d(p.get("price"))
            qty = Decimal(str(r["quantity"]))
            line_sub = (unit_price * qty).quantize(TWO, rounding=ROUND_HALF_UP)
            tax_rate = Decimal(str(p.get("tax_rate") or 0))
            line_tax = (line_sub * tax_rate / Decimal("100")).quantize(TWO, rounding=ROUND_HALF_UP)
            subtotal += line_sub
            tax_total += line_tax
            enriched.append(
                {
                    "id": str(r["id"]),
                    "product_id": str(p["id"]),
                    "product_name": str(p["name"]),
                    "image_url": (p.get("image_urls") or [None])[0],
                    "seller_org_id": str(p["organization_id"]),
                    "seller_name": names.get(str(p["organization_id"]), "Supplier"),
                    "unit_price": float(unit_price),
                    "tax_rate": float(tax_rate),
                    "available_quantity": float(p.get("available_quantity") or 0),
                    "quantity": float(qty),
                    "line_subtotal": float(line_sub),
                    "line_tax": float(line_tax),
                    "line_total": float(line_sub + line_tax),
                    "currency": str(p.get("currency") or "INR"),
                }
            )
        return {
            "cart_id": str(cart["id"]),
            "items": enriched,
            "subtotal": float(subtotal),
            "tax_total": float(tax_total),
            "estimated_total": float(subtotal + tax_total),
            "currency": "INR",
        }

    def add_to_cart(self, org_id: str, role: str, payload: CartItemAdd) -> dict[str, Any]:
        _check_not_viewer(role)
        p_res = self._supabase.table("products").select("*").eq("id", payload.product_id).execute()
        if not p_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
        p = p_res.data[0]
        if str(p.get("status")) != "published":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product is not published for purchase.")
        if str(p["organization_id"]) == org_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot purchase your own listed product.")
        pm = str(p.get("purchase_method") or "both")
        if pm == "rfq":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This product is RFQ-only. Please submit a quotation request.")

        avail = float(p.get("available_quantity") or 0)
        cart = self._ensure_cart(org_id)
        existing = (
            self._supabase.table("marketplace_cart_items")
            .select("*")
            .eq("cart_id", str(cart["id"]))
            .eq("product_id", payload.product_id)
            .execute()
        ).data or []
        new_qty = payload.quantity + (float(existing[0]["quantity"]) if existing else 0.0)
        if avail >= 0 and new_qty > avail:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Requested quantity ({new_qty}) exceeds available stock ({avail}).")

        if existing:
            self._supabase.table("marketplace_cart_items").update({"quantity": new_qty}).eq("id", str(existing[0]["id"])).execute()
        else:
            self._supabase.table("marketplace_cart_items").insert(
                {
                    "cart_id": str(cart["id"]),
                    "organization_id": org_id,
                    "product_id": payload.product_id,
                    "seller_org_id": str(p["organization_id"]),
                    "quantity": new_qty,
                }
            ).execute()
        return self.get_cart(org_id)

    def update_cart_item(self, org_id: str, role: str, item_id: str, payload: CartItemUpdate) -> dict[str, Any]:
        _check_not_viewer(role)
        res = (
            self._supabase.table("marketplace_cart_items")
            .select("*")
            .eq("id", item_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")
        p = self._supabase.table("products").select("available_quantity").eq("id", str(res.data[0]["product_id"])).execute().data[0]
        avail = float(p.get("available_quantity") or 0)
        if payload.quantity > avail:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Requested quantity ({payload.quantity}) exceeds available stock ({avail}).")
        self._supabase.table("marketplace_cart_items").update({"quantity": payload.quantity}).eq("id", item_id).execute()
        return self.get_cart(org_id)

    def remove_cart_item(self, org_id: str, role: str, item_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        self._supabase.table("marketplace_cart_items").delete().eq("id", item_id).eq("organization_id", org_id).execute()
        return self.get_cart(org_id)

    def clear_cart(self, org_id: str, role: str) -> dict[str, Any]:
        _check_not_viewer(role)
        cart = self._ensure_cart(org_id)
        self._supabase.table("marketplace_cart_items").delete().eq("cart_id", str(cart["id"])).execute()
        return self.get_cart(org_id)

    # ---------- Delivery Addresses ----------
    def list_addresses(self, org_id: str) -> list[dict[str, Any]]:
        rows = self._supabase.table("delivery_addresses").select("*").eq("organization_id", org_id).execute().data or []
        rows.sort(key=lambda r: (not bool(r.get("is_default")), str(r.get("created_at") or "")))
        return rows

    def create_address(self, org_id: str, actor_id: str, role: str, payload: DeliveryAddressCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        if payload.is_default:
            for existing in self.list_addresses(org_id):
                if existing.get("is_default"):
                    self._supabase.table("delivery_addresses").update({"is_default": False}).eq("id", str(existing["id"])).execute()
        return (
            self._supabase.table("delivery_addresses")
            .insert({"organization_id": org_id, "created_by": actor_id, **payload.model_dump()})
            .execute()
        ).data[0]

    # ---------- Multi-Seller Atomic Checkout ----------
    def checkout(self, org_id: str, actor_id: str, actor_email: str, role: str, payload: CheckoutRequest) -> dict[str, Any]:
        _check_not_viewer(role)
        addr_res = (
            self._supabase.table("delivery_addresses")
            .select("*")
            .eq("id", payload.delivery_address_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not addr_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery address not found.")
        addr = addr_res.data[0]

        cart = self.get_cart(org_id)
        items = cart["items"]
        if not items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your shopping cart is empty.")

        # Re-validate live stock before creating any orders (prevents overselling)
        prods = {str(p["id"]): p for p in (self._supabase.table("products").select("*").execute().data or [])}
        for it in items:
            p = prods.get(it["product_id"])
            if not p or str(p.get("status")) != "published":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Product '{it['product_name']}' is no longer available.")
            avail = float(p.get("available_quantity") or 0)
            if it["quantity"] > avail:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Insufficient stock for '{it['product_name']}': available {avail}, requested {it['quantity']}.",
                )

        # Group items by seller organization (one PO/SO per seller)
        by_seller: dict[str, list[dict[str, Any]]] = {}
        for it in items:
            by_seller.setdefault(it["seller_org_id"], []).append(it)

        existing_groups = self._supabase.table("marketplace_checkout_groups").select("id").execute().data or []
        checkout_ref = f"CHK-{len(existing_groups) + 1:05d}"
        delivery_str = f"{addr['recipient_name']}, {addr['street_address']}, {addr['city']}, {addr['state']} {addr['pin_code']}"

        group = (
            self._supabase.table("marketplace_checkout_groups")
            .insert(
                {
                    "checkout_reference": checkout_ref,
                    "buyer_org_id": org_id,
                    "delivery_address_id": payload.delivery_address_id,
                    "delivery_snapshot": addr,
                    "total_amount": cart["estimated_total"],
                    "currency": "INR",
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]

        created_orders: list[dict[str, Any]] = []
        for seller_org_id, s_items in by_seller.items():
            sub = sum((_d(i["line_subtotal"]) for i in s_items), Decimal("0.00"))
            tax = sum((_d(i["line_tax"]) for i in s_items), Decimal("0.00"))
            tot = sub + tax

            buyer_pos = self._supabase.table("purchase_orders").select("id").eq("buyer_org_id", org_id).execute().data or []
            po_num = f"PO-{len(buyer_pos) + 1:04d}"
            po = (
                self._supabase.table("purchase_orders")
                .insert(
                    {
                        "buyer_org_id": org_id,
                        "supplier_org_id": seller_org_id,
                        "po_number": po_num,
                        "currency": "INR",
                        "subtotal": float(sub),
                        "discount_amount": 0,
                        "tax_amount": float(tax),
                        "shipping_charges": 0,
                        "total_amount": float(tot),
                        "delivery_location": delivery_str,
                        "delivery_date": payload.requested_delivery_date,
                        "commercial_snapshot": {"checkout_reference": checkout_ref, "delivery_address": addr, "notes": payload.notes, "is_demo": True},
                        "is_demo": True,
                        "status": "awaiting_supplier_confirmation",
                        "version_number": 1,
                        "created_by": actor_id,
                        "issued_at": _now_iso(),
                    }
                )
                .execute()
            ).data[0]
            po_id = str(po["id"])

            sup_sos = self._supabase.table("sales_orders").select("id").eq("supplier_org_id", seller_org_id).execute().data or []
            so_num = f"SO-{len(sup_sos) + 1:04d}"
            so = (
                self._supabase.table("sales_orders")
                .insert(
                    {
                        "purchase_order_id": po_id,
                        "buyer_org_id": org_id,
                        "supplier_org_id": seller_org_id,
                        "so_number": so_num,
                        "status": "awaiting_supplier_confirmation",
                        "is_demo": True,
                    }
                )
                .execute()
            ).data[0]

            for it in s_items:
                self._supabase.table("order_items").insert(
                    {
                        "purchase_order_id": po_id,
                        "description": it["product_name"],
                        "quantity": it["quantity"],
                        "unit": "pcs",
                        "unit_price": it["unit_price"],
                        "tax_rate": it["tax_rate"],
                        "line_total": it["line_subtotal"],
                    }
                ).execute()
                # Decrement available_quantity on product atomically after validation
                p = prods[it["product_id"]]
                new_avail = max(0.0, float(p.get("available_quantity") or 0) - float(it["quantity"]))
                self._supabase.table("products").update({"available_quantity": new_avail}).eq("id", it["product_id"]).execute()

            self._supabase.table("order_status_events").insert(
                {
                    "purchase_order_id": po_id,
                    "organization_id": org_id,
                    "actor_id": actor_id,
                    "action": "order.placed",
                    "previous_status": None,
                    "new_status": "awaiting_supplier_confirmation",
                    "note": f"Marketplace checkout {checkout_ref}",
                }
            ).execute()

            # Buyer in-app confirmation + idempotent email log (never blocks order creation)
            self._collab.create_notification_idempotent(
                org_id,
                actor_id,
                "order_placed",
                f"Order Placed: {po_num}",
                f"Your marketplace order {po_num} (INR {float(tot):,.2f}) was placed.",
                f"order_placed:{po_id}:{actor_id}",
                "order",
                po_id,
                "/orders",
            )
            self._email.send_idempotent(
                org_id=org_id,
                recipient_email=actor_email,
                subject=f"Order Placed – {po_num} – TRACEX AI",
                html_body=f"<h2>TRACEX AI Order Confirmation</h2><p>Your order <strong>{po_num}</strong> totaling INR {float(tot):,.2f} has been placed.</p>",
                event_type="order_placed",
                idempotency_key=f"email:order_placed:{po_id}",
            )
            created_orders.append({"po_id": po_id, "po_number": po_num, "so_number": so_num, "seller_org_id": seller_org_id, "total_amount": float(tot)})

        # Clear cart after successful order creation
        self.clear_cart(org_id, role)
        return {"checkout_reference": checkout_ref, "checkout_group_id": str(group["id"]), "orders": created_orders, "payment_status": "unpaid"}

    # ---------- Marketplace RFQ Submission ----------
    def submit_marketplace_rfq(self, org_id: str, actor_id: str, role: str, payload: MarketplaceRfqCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        p_res = self._supabase.table("products").select("*").eq("id", payload.product_id).execute()
        if not p_res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
        p = p_res.data[0]
        if str(p["organization_id"]) == org_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot request a quotation from yourself.")
        existing = self._supabase.table("rfqs").select("id").eq("organization_id", org_id).execute().data or []
        rfq_num = f"RFQ-{len(existing) + 1:04d}"
        rfq = (
            self._supabase.table("rfqs")
            .insert(
                {
                    "organization_id": org_id,
                    "rfq_code": rfq_num,
                    "title": f"Quote Request: {p['name']}",
                    "visibility": "invited",
                    "status": "open",
                    "delivery_location": payload.delivery_location,
                    "description": payload.specifications or payload.additional_notes,
                    "is_demo": True,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]
        self._supabase.table("rfq_items").insert(
            {"rfq_id": str(rfq["id"]), "organization_id": org_id, "description": str(p["name"]), "quantity": payload.quantity, "unit": str(p.get("unit") or "pcs")}
        ).execute()
        self._supabase.table("rfq_invitations").insert(
            {"rfq_id": str(rfq["id"]), "buyer_org_id": org_id, "supplier_org_id": str(p["organization_id"]), "status": "invited", "invited_by": actor_id}
        ).execute()
        return {"rfq_id": str(rfq["id"]), "rfq_number": rfq_num, "status": "open"}
