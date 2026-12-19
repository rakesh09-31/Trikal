"""AI extraction, review, correction, and human verification endpoints under /api/v1/documents."""

from fastapi import APIRouter, Depends
from supabase import Client

from app.core.config import Settings, get_settings
from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.extraction import (
    DocumentExtractionResponse,
    ExtractionPatchRequest,
    VerificationActionRequest,
)
from app.services.extraction_service import ExtractionService

router = APIRouter(prefix="/documents", tags=["extraction"])


@router.post(
    "/{document_id}/extract",
    response_model=DocumentExtractionResponse,
    summary="Run OCR and Gemini extraction pipeline",
)
def extract_document(
    document_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentExtractionResponse:
    service = ExtractionService(supabase, settings)
    return service.run_extraction(
        org_id=membership.organization_id,
        actor_id=user.user_id,
        document_id=document_id,
        force_reprocess=False,
    )


@router.post(
    "/{document_id}/reprocess",
    response_model=DocumentExtractionResponse,
    summary="Force re-run extraction pipeline bypassing cache",
)
def reprocess_document(
    document_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentExtractionResponse:
    service = ExtractionService(supabase, settings)
    return service.run_extraction(
        org_id=membership.organization_id,
        actor_id=user.user_id,
        document_id=document_id,
        force_reprocess=True,
    )


@router.get(
    "/{document_id}/extraction",
    response_model=DocumentExtractionResponse,
    summary="Get extraction results, field traceability, and history",
)
def get_document_extraction(
    document_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentExtractionResponse:
    service = ExtractionService(supabase, settings)
    return service.get_extraction(membership.organization_id, document_id)


@router.patch(
    "/{document_id}/extraction",
    response_model=DocumentExtractionResponse,
    summary="Save human corrections to extracted fields or line items",
)
def patch_document_extraction(
    document_id: str,
    payload: ExtractionPatchRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentExtractionResponse:
    service = ExtractionService(supabase, settings)
    return service.patch_extraction(
        org_id=membership.organization_id,
        actor_id=user.user_id,
        document_id=document_id,
        payload=payload,
    )


@router.post(
    "/{document_id}/verify",
    response_model=DocumentExtractionResponse,
    summary="Explicitly verify extracted document data",
)
def verify_document(
    document_id: str,
    payload: VerificationActionRequest = VerificationActionRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentExtractionResponse:
    service = ExtractionService(supabase, settings)
    return service.verify_document(
        org_id=membership.organization_id,
        actor_id=user.user_id,
        document_id=document_id,
        payload=payload,
    )


@router.post(
    "/{document_id}/reject",
    response_model=DocumentExtractionResponse,
    summary="Reject extracted document data",
)
def reject_document(
    document_id: str,
    payload: VerificationActionRequest = VerificationActionRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> DocumentExtractionResponse:
    service = ExtractionService(supabase, settings)
    return service.reject_document(
        org_id=membership.organization_id,
        actor_id=user.user_id,
        document_id=document_id,
        payload=payload,
    )
