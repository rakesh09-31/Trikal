"""Platform Admin API routes for Marketplace, Company, Image & Analytics Management."""

from fastapi import APIRouter, Depends, File, Query, UploadFile
from supabase import Client

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_supabase_admin, require_platform_admin
from app.schemas.admin_marketplace import (
    AdminCompanyStatusUpdate,
    AdminProductCreate,
    AdminProductUpdate,
)
from app.services.admin_marketplace import AdminMarketplaceService

router = APIRouter(prefix="/admin/marketplace", tags=["admin-marketplace"])


@router.get("/analytics")
def get_admin_analytics(
    _admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AdminMarketplaceService(supabase).get_analytics()


@router.get("/products")
def list_admin_products(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    organization_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    _admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AdminMarketplaceService(supabase).list_products(search, category, organization_id, status_filter)


@router.post("/products", status_code=201)
def create_admin_product(
    payload: AdminProductCreate,
    admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AdminMarketplaceService(supabase).create_product(payload, admin.user_id)


@router.patch("/products/{product_id}")
def update_admin_product(
    product_id: str,
    payload: AdminProductUpdate,
    admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AdminMarketplaceService(supabase).update_product(product_id, payload, admin.user_id)


@router.delete("/products/{product_id}")
def delete_admin_product(
    product_id: str,
    admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AdminMarketplaceService(supabase).delete_product(product_id, admin.user_id)


@router.post("/upload-image")
async def upload_admin_product_image(
    file: UploadFile = File(...),
    _admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> dict:
    content = await file.read()
    return AdminMarketplaceService(supabase).upload_product_image(
        supabase_url=settings.SUPABASE_URL,
        filename=file.filename or "product.png",
        content_type=file.content_type or "application/octet-stream",
        data=content,
    )


@router.get("/companies")
def list_admin_companies(
    industry: str | None = Query(default=None),
    search: str | None = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AdminMarketplaceService(supabase).list_companies(industry, search)


@router.patch("/companies/{organization_id}/status")
def update_admin_company_status(
    organization_id: str,
    payload: AdminCompanyStatusUpdate,
    admin: AuthenticatedUser = Depends(require_platform_admin),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AdminMarketplaceService(supabase).set_company_status(organization_id, payload, admin.user_id)
