"""Phase B FastAPI routes: Products, Services, Categories, Warehouses & Inventory."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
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
from app.services.catalog import CatalogInventoryService

router = APIRouter(tags=["catalog"])


@router.get("/product-categories", response_model=list[CategoryResponse])
def list_categories(
    industry: str | None = Query(default=None),
    _membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[CategoryResponse]:
    return CatalogInventoryService(supabase).list_categories(industry=industry)


@router.post("/product-categories", response_model=CategoryResponse, status_code=201)
def create_category(
    payload: CategoryCreate,
    _membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> CategoryResponse:
    return CatalogInventoryService(supabase).create_category(payload)


@router.get("/products", response_model=list[ProductResponse])
def list_products(
    mine_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
    min_price: float | None = Query(default=None),
    max_price: float | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[ProductResponse]:
    return CatalogInventoryService(supabase).list_products(
        org_id=membership.organization_id,
        mine_only=mine_only,
        search=search,
        industry=industry,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
    )


@router.post("/products", response_model=ProductResponse, status_code=201)
def create_product(
    payload: ProductCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ProductResponse:
    return CatalogInventoryService(supabase).create_product(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ProductResponse:
    return CatalogInventoryService(supabase).get_product(membership.organization_id, product_id)


@router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: str,
    payload: ProductUpdate,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ProductResponse:
    return CatalogInventoryService(supabase).update_product(
        membership.organization_id, membership.role, product_id, payload
    )


@router.delete("/products/{product_id}", response_model=ProductResponse)
def archive_product(
    product_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ProductResponse:
    return CatalogInventoryService(supabase).archive_product(
        membership.organization_id, membership.role, product_id
    )


@router.get("/services", response_model=list[ServiceResponse])
def list_services(
    mine_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[ServiceResponse]:
    return CatalogInventoryService(supabase).list_services(
        org_id=membership.organization_id, search=search, industry=industry, mine_only=mine_only
    )


@router.post("/services", response_model=ServiceResponse, status_code=201)
def create_service(
    payload: ServiceCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ServiceResponse:
    return CatalogInventoryService(supabase).create_service(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.patch("/services/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: str,
    payload: ServiceUpdate,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ServiceResponse:
    return CatalogInventoryService(supabase).update_service(
        membership.organization_id, membership.role, service_id, payload
    )


@router.delete("/services/{service_id}", response_model=ServiceResponse)
def archive_service(
    service_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ServiceResponse:
    return CatalogInventoryService(supabase).archive_service(
        membership.organization_id, membership.role, service_id
    )


@router.get("/warehouses", response_model=list[WarehouseResponse])
def list_warehouses(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[WarehouseResponse]:
    return CatalogInventoryService(supabase).list_warehouses(membership.organization_id)


@router.post("/warehouses", response_model=WarehouseResponse, status_code=201)
def create_warehouse(
    payload: WarehouseCreate,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> WarehouseResponse:
    return CatalogInventoryService(supabase).create_warehouse(
        membership.organization_id, membership.role, payload
    )


@router.patch("/warehouses/{warehouse_id}", response_model=WarehouseResponse)
def update_warehouse(
    warehouse_id: str,
    payload: WarehouseUpdate,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> WarehouseResponse:
    return CatalogInventoryService(supabase).update_warehouse(
        membership.organization_id, membership.role, warehouse_id, payload
    )


@router.get("/inventory", response_model=list[InventoryBalanceResponse])
def list_inventory(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[InventoryBalanceResponse]:
    return CatalogInventoryService(supabase).list_inventory(membership.organization_id)


@router.get("/inventory/summary", response_model=InventorySummaryResponse)
def get_inventory_summary(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> InventorySummaryResponse:
    return CatalogInventoryService(supabase).get_inventory_summary(membership.organization_id)


@router.get("/inventory/movements", response_model=list[InventoryMovementResponse])
def list_inventory_movements(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[InventoryMovementResponse]:
    return CatalogInventoryService(supabase).list_movements(membership.organization_id)


@router.post("/inventory/receive")
def receive_stock(
    payload: StockOpRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CatalogInventoryService(supabase).receive_stock(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.post("/inventory/dispatch")
def dispatch_stock(
    payload: StockOpRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CatalogInventoryService(supabase).dispatch_stock(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.post("/inventory/reserve")
def reserve_stock(
    payload: StockOpRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CatalogInventoryService(supabase).reserve_stock(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.post("/inventory/release")
def release_stock(
    payload: StockOpRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CatalogInventoryService(supabase).release_stock(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.post("/inventory/transfer")
def transfer_stock(
    payload: StockTransferRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CatalogInventoryService(supabase).transfer_stock(
        membership.organization_id, user.user_id, membership.role, payload
    )


@router.post("/inventory/adjust")
def adjust_stock(
    payload: StockAdjustRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return CatalogInventoryService(supabase).adjust_stock(
        membership.organization_id, user.user_id, membership.role, payload
    )
