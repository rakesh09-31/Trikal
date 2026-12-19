"""Receivables Intelligence and Transaction Evidence Passport API endpoints."""

from datetime import datetime, timezone
import logging
from typing import Any, Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from supabase import Client

from app.core.config import Settings, get_settings
from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.receivables import (
    ChainReceivablesResponse,
    EvidencePassportResponse,
    InvoiceReceivableDetail,
    InvoiceReceivableItem,
    PaymentRecordItem,
    ReceivablesSummaryResponse,
)
from app.services.graph_reconciliation_service import GraphReconciliationService
from app.services.pdf_generator import build_evidence_passport_pdf
from app.services.receivables import ReceivablesService

logger = logging.getLogger("tracex.passports")
router = APIRouter(tags=["receivables"])


def _extract_signed_url(raw: Any) -> str:
    if isinstance(raw, dict):
        url = raw.get("signedURL") or raw.get("signedUrl") or raw.get("signed_url")
        if url:
            return str(url)
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Failed to generate signed download URL for Evidence Passport.",
    )


@router.get(
    "/receivables/summary",
    response_model=ReceivablesSummaryResponse,
    summary="Organization-wide deterministic receivables summary",
)
def get_receivables_summary(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ReceivablesSummaryResponse:
    return ReceivablesService(supabase).get_summary(membership.organization_id)


@router.get(
    "/receivables/invoices",
    response_model=list[InvoiceReceivableItem],
    summary="List invoice-level receivables with filters and sorting",
)
def list_receivable_invoices(
    search: str | None = Query(default=None),
    payment_status: str | None = Query(default=None),
    overdue_only: bool = Query(default=False),
    chain_id: str | None = Query(default=None),
    sort_by: Literal["outstanding_amount", "invoice_date", "due_date"] = Query(
        default="outstanding_amount"
    ),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[InvoiceReceivableItem]:
    return ReceivablesService(supabase).list_invoices(
        org_id=membership.organization_id,
        search=search,
        payment_status=payment_status,
        overdue_only=overdue_only,
        chain_id=chain_id,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.get(
    "/receivables/invoices/{invoice_id}",
    response_model=InvoiceReceivableDetail,
    summary="Detailed invoice receivable view with linked payment records",
)
def get_receivable_invoice(
    invoice_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> InvoiceReceivableDetail:
    return ReceivablesService(supabase).get_invoice_detail(membership.organization_id, invoice_id)


@router.get(
    "/receivables/invoices/{invoice_id}/payments",
    response_model=list[PaymentRecordItem],
    summary="Payment records evaluated for a specific invoice",
)
def get_invoice_payments(
    invoice_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[PaymentRecordItem]:
    return ReceivablesService(supabase).get_invoice_payments(membership.organization_id, invoice_id)


@router.get(
    "/chains/{chain_id}/receivables",
    response_model=ChainReceivablesResponse,
    summary="Receivables intelligence summary for a specific transaction chain",
)
def get_chain_receivables(
    chain_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> ChainReceivablesResponse:
    return ReceivablesService(supabase).get_chain_receivables(membership.organization_id, chain_id)


@router.post(
    "/chains/{chain_id}/evidence-passport",
    response_model=EvidencePassportResponse,
    status_code=201,
    summary="Generate and store a Transaction Evidence Passport PDF",
)
def generate_evidence_passport(
    chain_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> EvidencePassportResponse:
    org_id = membership.organization_id
    chain_res = (
        supabase.table("transaction_chains")
        .select("*")
        .eq("id", chain_id)
        .eq("organization_id", org_id)
        .execute()
    )
    if not chain_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction chain not found in this organization.",
        )
    chain = chain_res.data[0]

    buyer: dict[str, Any] | None = None
    if chain.get("counterparty_id"):
        b_res = (
            supabase.table("counterparties")
            .select("*")
            .eq("id", str(chain["counterparty_id"]))
            .eq("organization_id", org_id)
            .execute()
        )
        buyer = b_res.data[0] if b_res.data else None

    docs_res = (
        supabase.table("documents")
        .select("*")
        .eq("organization_id", org_id)
        .eq("chain_id", chain_id)
        .execute()
    )
    docs = list(docs_res.data or [])

    graph_svc = GraphReconciliationService(supabase)
    graph = graph_svc.get_evidence_graph(org_id, chain_id)

    reconciliation_dict: dict[str, Any] | None = None
    try:
        rec = graph_svc.get_latest_reconciliation(org_id, chain_id)
        reconciliation_dict = rec.model_dump()
    except HTTPException:
        reconciliation_dict = None

    receivables = ReceivablesService(supabase).get_chain_receivables(org_id, chain_id)

    logs_res = (
        supabase.table("audit_logs")
        .select("*")
        .eq("organization_id", org_id)
        .eq("chain_id", chain_id)
        .execute()
    )
    audit_logs = sorted(
        list(logs_res.data or []),
        key=lambda r: str(r.get("created_at") or ""),
        reverse=True,
    )

    report_id = str(uuid.uuid4())
    report_code = f"EP-{chain['chain_code']}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
    file_name = f"tracex-evidence-passport-{chain['chain_code']}.pdf"
    storage_path = f"{org_id}/{chain_id}/exports/{report_id}/{file_name}"

    pdf_bytes = build_evidence_passport_pdf(
        report_code=report_code,
        organization_name=membership.organization_name,
        chain=chain,
        buyer=buyer,
        documents=docs,
        links=[lk.model_dump() for lk in graph.links],
        missing_categories=graph.missing_categories,
        reconciliation=reconciliation_dict,
        receivables=receivables.model_dump(),
        audit_logs=audit_logs,
    )

    bucket = settings.SUPABASE_STORAGE_BUCKET
    try:
        supabase.storage.from_(bucket).upload(
            path=storage_path,
            file=pdf_bytes,
            file_options={"content-type": "application/pdf", "upsert": "false"},
        )
    except Exception as exc:
        logger.error("Failed to upload Evidence Passport PDF %s: %s", storage_path, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to store generated PDF report in private Storage.",
        ) from exc

    export_res = (
        supabase.table("pdf_exports")
        .insert(
            {
                "id": report_id,
                "organization_id": org_id,
                "chain_id": chain_id,
                "report_code": report_code,
                "storage_bucket": bucket,
                "storage_path": storage_path,
                "file_name": file_name,
                "file_size_bytes": len(pdf_bytes),
                "generated_by": user.user_id,
            }
        )
        .execute()
    )
    row = export_res.data[0]

    signed_raw = supabase.storage.from_(bucket).create_signed_url(
        storage_path, settings.SIGNED_URL_EXPIRES_SECONDS, {"download": True}
    )
    signed_url = _extract_signed_url(signed_raw)

    try:
        supabase.table("audit_logs").insert(
            {
                "organization_id": org_id,
                "chain_id": chain_id,
                "actor_id": user.user_id,
                "action": "evidence_passport.generated",
                "details": {"report_id": report_id, "report_code": report_code},
            }
        ).execute()
    except Exception as exc:
        logger.warning("Failed to record passport audit log: %s", exc)

    return EvidencePassportResponse(
        id=str(row["id"]),
        report_code=report_code,
        chain_id=chain_id,
        chain_code=str(chain["chain_code"]),
        file_name=file_name,
        file_size_bytes=len(pdf_bytes),
        generated_by=user.user_id,
        created_at=str(row.get("created_at") or ""),
        download_url=signed_url,
        expires_in=settings.SIGNED_URL_EXPIRES_SECONDS,
    )


@router.get(
    "/evidence-passports",
    response_model=list[EvidencePassportResponse],
    summary="List historical generated Evidence Passport PDFs",
)
def list_evidence_passports(
    chain_id: str | None = Query(default=None),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[EvidencePassportResponse]:
    res = (
        supabase.table("pdf_exports")
        .select("*")
        .eq("organization_id", membership.organization_id)
        .execute()
    )
    rows = list(res.data or [])
    if chain_id:
        rows = [r for r in rows if str(r.get("chain_id") or "") == chain_id]
    rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)

    return [
        EvidencePassportResponse(
            id=str(r["id"]),
            report_code=str(r.get("report_code") or r["id"][:8]),
            chain_id=str(r["chain_id"]),
            file_name=str(r["file_name"]),
            file_size_bytes=int(r.get("file_size_bytes") or 0),
            generated_by=str(r["generated_by"]),
            created_at=str(r.get("created_at") or ""),
        )
        for r in rows
    ]


@router.get(
    "/evidence-passports/{report_id}/download",
    response_model=EvidencePassportResponse,
    summary="Generate short-lived signed download URL for an Evidence Passport",
)
def download_evidence_passport(
    report_id: str,
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
    settings: Settings = Depends(get_settings),
) -> EvidencePassportResponse:
    res = (
        supabase.table("pdf_exports")
        .select("*")
        .eq("id", report_id)
        .eq("organization_id", membership.organization_id)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence Passport report not found in this organization.",
        )
    r = res.data[0]
    bucket = str(r.get("storage_bucket") or settings.SUPABASE_STORAGE_BUCKET)
    signed_raw = supabase.storage.from_(bucket).create_signed_url(
        str(r["storage_path"]), settings.SIGNED_URL_EXPIRES_SECONDS, {"download": True}
    )
    url = _extract_signed_url(signed_raw)
    return EvidencePassportResponse(
        id=str(r["id"]),
        report_code=str(r.get("report_code") or r["id"][:8]),
        chain_id=str(r["chain_id"]),
        file_name=str(r["file_name"]),
        file_size_bytes=int(r.get("file_size_bytes") or 0),
        generated_by=str(r["generated_by"]),
        created_at=str(r.get("created_at") or ""),
        download_url=url,
        expires_in=settings.SIGNED_URL_EXPIRES_SECONDS,
    )
