"""Document upload, preview, download, and management endpoints under /api/v1/documents."""

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from supabase import Client

from app.core.config import Settings, get_settings
from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.documents import (
    DocumentCategory,
    DocumentResponse,
    DocumentUpdate,
    PaginatedDocuments,
    SignedDownloadResponse,
)
from app.services.documents import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=201, summary="Upload evidence document")
async def upload_document(
    chain_id: str = Form(...),
    category: DocumentCategory = Form(...),
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentResponse:
    content = await file.read()
    service = DocumentService(supabase, settings)
    return service.upload_document(
        org_id=membership.organization_id,
        actor_id=user.user_id,
        chain_id=chain_id,
        category=category,
        filename=file.filename or "",
        declared_mime=file.content_type,
        content=content,
    )


@router.get("", response_model=PaginatedDocuments, summary="List documents for organization")
def list_documents(
    chain_id: str | None = Query(default=None),
    category: DocumentCategory | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> PaginatedDocuments:
    service = DocumentService(supabase, settings)
    return service.list_documents(
        org_id=membership.organization_id,
        chain_id=chain_id,
        category=category,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/{document_id}", response_model=DocumentResponse, summary="Get document metadata and signed preview URL")
def get_document(
    document_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentResponse:
    service = DocumentService(supabase, settings)
    return service.get_document(membership.organization_id, document_id)


@router.get(
    "/{document_id}/download",
    response_model=SignedDownloadResponse,
    summary="Generate short-lived signed download URL",
)
def download_document(
    document_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> SignedDownloadResponse:
    service = DocumentService(supabase, settings)
    return service.get_download_url(membership.organization_id, document_id)


@router.patch("/{document_id}", response_model=DocumentResponse, summary="Update document metadata")
def update_document(
    document_id: str,
    payload: DocumentUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentResponse:
    service = DocumentService(supabase, settings)
    return service.update_document(
        membership.organization_id, user.user_id, document_id, payload
    )


@router.delete("/{document_id}", summary="Delete document from Storage and database")
def delete_document(
    document_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> dict:
    service = DocumentService(supabase, settings)
    return service.delete_document(membership.organization_id, user.user_id, document_id)
