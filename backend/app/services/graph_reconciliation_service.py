"""Supabase persistence & audit service for Evidence Graph links and Reconciliation."""

from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.reconciliation import (
    ComparisonPanel,
    DiscrepancyResponse,
    DiscrepancyUpdate,
    EvidenceGraphResponse,
    EvidenceLinkCreate,
    EvidenceLinkResponse,
    EvidenceLinkUpdate,
    GraphNode,
    ReconciliationResponse,
)
from app.services.matcher import LEGACY_CATEGORY_MAP, suggest_evidence_links
from app.services.reconciler import CORE_CATEGORIES, run_deterministic_reconciliation

logger = logging.getLogger("tracex.reconciliation")


def _cat(raw: Any) -> str:
    s = str(raw or "")
    return LEGACY_CATEGORY_MAP.get(s, s)


def _link_to_response(row: dict[str, Any]) -> EvidenceLinkResponse:
    return EvidenceLinkResponse(
        id=str(row["id"]),
        chain_id=str(row["chain_id"]),
        source_document_id=str(row["source_document_id"]),
        target_document_id=str(row["target_document_id"]),
        link_type=str(row["link_type"]),  # type: ignore[arg-type]
        status=str(row.get("status") or "suggested"),  # type: ignore[arg-type]
        confidence=float(row["confidence"]) if row.get("confidence") is not None else None,
        reasons=list(row.get("reasons") or []),
        created_at=str(row["created_at"]) if row.get("created_at") else None,
        reviewed_at=str(row["reviewed_at"]) if row.get("reviewed_at") else None,
    )


def _disc_to_response(row: dict[str, Any]) -> DiscrepancyResponse:
    sev = str(row.get("severity") or "medium")
    if sev == "warning":
        sev = "medium"
    elif sev == "info":
        sev = "informational"
    review_status = str(row.get("review_status") or ("resolved" if row.get("resolved") else "open"))
    return DiscrepancyResponse(
        id=str(row["id"]),
        reconciliation_id=str(row["reconciliation_id"]),
        chain_id=str(row["chain_id"]),
        comparison_type=row.get("comparison_type"),
        rule_code=str(row["rule_code"]),
        severity=sev,  # type: ignore[arg-type]
        message=str(row["message"]),
        expected_value=row.get("expected_value"),
        actual_value=row.get("actual_value"),
        difference=row.get("difference"),
        source_doc_id=str(row["source_doc_id"]) if row.get("source_doc_id") else None,
        target_doc_id=str(row["target_doc_id"]) if row.get("target_doc_id") else None,
        review_status=review_status,  # type: ignore[arg-type]
        resolved=bool(row.get("resolved", False)),
        resolution_note=row.get("resolution_note"),
        resolved_at=str(row["resolved_at"]) if row.get("resolved_at") else None,
    )


class GraphReconciliationService:
    """Organization-scoped service for Evidence Graph links and deterministic reconciliation."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _log_audit(
        self,
        org_id: str,
        actor_id: str,
        chain_id: str | None,
        action: str,
        details: dict[str, Any],
    ) -> None:
        try:
            self._supabase.table("audit_logs").insert(
                {
                    "organization_id": org_id,
                    "chain_id": chain_id,
                    "actor_id": actor_id,
                    "action": action,
                    "details": details,
                }
            ).execute()
        except Exception as exc:
            logger.warning("Audit log write failed for %s: %s", action, exc)

    def _get_chain(self, org_id: str, chain_id: str) -> dict[str, Any]:
        res = (
            self._supabase.table("transaction_chains")
            .select("*")
            .eq("id", chain_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction chain not found in this organization.",
            )
        return res.data[0]

    def _get_chain_docs(self, org_id: str, chain_id: str) -> list[dict[str, Any]]:
        res = (
            self._supabase.table("documents")
            .select("*")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        )
        return list(res.data or [])

    def get_evidence_graph(self, org_id: str, chain_id: str) -> EvidenceGraphResponse:
        chain = self._get_chain(org_id, chain_id)
        docs = self._get_chain_docs(org_id, chain_id)

        present_cats: set[str] = set()
        nodes: list[GraphNode] = []
        for d in docs:
            c = _cat(d.get("doc_type"))
            present_cats.add(c)
            ej = d.get("extracted_json") or {}
            fields = ej.get("fields", {}) if isinstance(ej, dict) and isinstance(ej.get("fields"), dict) else {}
            amt = fields.get("amount_paid") if c == "payment_record" else fields.get("total_amount")
            if amt is None:
                amt = d.get("total_amount")
            qty = (
                fields.get("ordered_quantity")
                or fields.get("delivered_quantity")
                or fields.get("accepted_quantity")
                or fields.get("invoiced_quantity")
                or fields.get("quantity")
            )
            nodes.append(
                GraphNode(
                    id=str(d["id"]),
                    doc_type=c,
                    document_number=d.get("document_number"),
                    document_date=str(d["document_date"]) if d.get("document_date") else None,
                    file_name=str(d["file_name"]),
                    amount=float(amt) if amt is not None else None,
                    quantity=float(qty) if qty is not None else None,
                    currency=str(d.get("currency") or "INR"),
                    verification_status=str(d.get("verification_status") or "pending"),
                    status=str(d.get("status") or "uploaded"),
                    is_missing_placeholder=False,
                )
            )

        missing = [key for key, _ in CORE_CATEGORIES if key not in present_cats]

        links_res = (
            self._supabase.table("evidence_links")
            .select("*")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        )
        links = [_link_to_response(r) for r in (links_res.data or [])]

        return EvidenceGraphResponse(
            chain_id=chain_id,
            chain_code=str(chain["chain_code"]),
            nodes=nodes,
            links=links,
            missing_categories=missing,
        )

    def create_evidence_link(
        self, org_id: str, actor_id: str, chain_id: str, payload: EvidenceLinkCreate
    ) -> EvidenceLinkResponse:
        self._get_chain(org_id, chain_id)
        if payload.source_document_id == payload.target_document_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot link a document to itself.",
            )

        docs = self._get_chain_docs(org_id, chain_id)
        doc_ids = {str(d["id"]) for d in docs}
        if payload.source_document_id not in doc_ids or payload.target_document_id not in doc_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Both documents must belong to this transaction chain and organization.",
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        insert_data = {
            "organization_id": org_id,
            "chain_id": chain_id,
            "source_document_id": payload.source_document_id,
            "target_document_id": payload.target_document_id,
            "link_type": payload.link_type,
            "status": payload.status,
            "confidence": 1.0 if payload.status == "confirmed" else None,
            "reasons": payload.reasons or ["Manually linked by user."],
            "created_by": actor_id,
            "reviewed_by": actor_id if payload.status == "confirmed" else None,
            "reviewed_at": now_iso if payload.status == "confirmed" else None,
        }
        res = self._supabase.table("evidence_links").insert(insert_data).execute()
        row = res.data[0]
        self._log_audit(
            org_id,
            actor_id,
            chain_id,
            "evidence_link.created",
            {
                "link_id": str(row["id"]),
                "link_type": payload.link_type,
                "new_status": payload.status,
            },
        )
        return _link_to_response(row)

    def update_evidence_link(
        self, org_id: str, actor_id: str, link_id: str, payload: EvidenceLinkUpdate
    ) -> EvidenceLinkResponse:
        existing_res = (
            self._supabase.table("evidence_links")
            .select("*")
            .eq("id", link_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not existing_res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Evidence link not found in this organization.",
            )
        existing = existing_res.data[0]
        prev_status = str(existing.get("status") or "suggested")
        now_iso = datetime.now(timezone.utc).isoformat()

        upd = (
            self._supabase.table("evidence_links")
            .update(
                {
                    "status": payload.status,
                    "reviewed_by": actor_id,
                    "reviewed_at": now_iso,
                }
            )
            .eq("id", link_id)
            .eq("organization_id", org_id)
            .execute()
        )
        self._log_audit(
            org_id,
            actor_id,
            str(existing["chain_id"]),
            "evidence_link.reviewed",
            {
                "link_id": link_id,
                "previous_status": prev_status,
                "new_status": payload.status,
                "explanation": payload.explanation,
            },
        )
        return _link_to_response(upd.data[0])

    def delete_evidence_link(self, org_id: str, actor_id: str, link_id: str) -> dict[str, Any]:
        existing_res = (
            self._supabase.table("evidence_links")
            .select("*")
            .eq("id", link_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not existing_res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Evidence link not found in this organization.",
            )
        existing = existing_res.data[0]
        self._supabase.table("evidence_links").delete().eq("id", link_id).eq(
            "organization_id", org_id
        ).execute()
        self._log_audit(
            org_id,
            actor_id,
            str(existing["chain_id"]),
            "evidence_link.deleted",
            {"link_id": link_id},
        )
        return {"deleted": True, "id": link_id}

    def match_documents(
        self, org_id: str, actor_id: str, chain_id: str
    ) -> list[EvidenceLinkResponse]:
        self._get_chain(org_id, chain_id)
        docs = self._get_chain_docs(org_id, chain_id)
        suggestions = suggest_evidence_links(docs)

        existing_res = (
            self._supabase.table("evidence_links")
            .select("*")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        )
        existing_keys = {
            (str(r["source_document_id"]), str(r["target_document_id"]), str(r["link_type"]))
            for r in (existing_res.data or [])
        }

        created: list[EvidenceLinkResponse] = []
        for s in suggestions:
            key = (s.source_document_id, s.target_document_id, s.link_type)
            if key in existing_keys:
                continue
            res = (
                self._supabase.table("evidence_links")
                .insert(
                    {
                        "organization_id": org_id,
                        "chain_id": chain_id,
                        "source_document_id": s.source_document_id,
                        "target_document_id": s.target_document_id,
                        "link_type": s.link_type,
                        "status": "suggested",
                        "confidence": s.confidence,
                        "reasons": s.reasons,
                        "created_by": actor_id,
                    }
                )
                .execute()
            )
            if res.data:
                created.append(_link_to_response(res.data[0]))

        self._log_audit(
            org_id,
            actor_id,
            chain_id,
            "evidence_links.auto_matched",
            {"suggested_count": len(created)},
        )
        return created

    def reconcile_chain(
        self, org_id: str, actor_id: str, chain_id: str
    ) -> ReconciliationResponse:
        self._get_chain(org_id, chain_id)
        docs = self._get_chain_docs(org_id, chain_id)

        line_items_by_doc: dict[str, list[dict[str, Any]]] = {}
        for d in docs:
            li_res = (
                self._supabase.table("document_line_items")
                .select("*")
                .eq("organization_id", org_id)
                .eq("document_id", str(d["id"]))
                .execute()
            )
            line_items_by_doc[str(d["id"])] = list(li_res.data or [])

        links_res = (
            self._supabase.table("evidence_links")
            .select("*")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        )
        confirmed_links = [
            r for r in (links_res.data or []) if str(r.get("status") or "suggested") == "confirmed"
        ]

        output = run_deterministic_reconciliation(
            docs=docs,
            line_items_by_doc=line_items_by_doc,
            confirmed_links=confirmed_links,
        )

        rec_insert = (
            self._supabase.table("reconciliation_results")
            .insert(
                {
                    "organization_id": org_id,
                    "chain_id": chain_id,
                    "overall_status": output.overall_status,
                    "completeness_score": output.completeness_score,
                    "matched_rules_count": output.matched_rules_count,
                    "failed_rules_count": output.failed_rules_count,
                    "summary_json": {
                        "comparisons": [c.model_dump() for c in output.comparisons],
                        "financial_summary": output.financial_summary,
                    },
                }
            )
            .execute()
        )
        rec_row = rec_insert.data[0]
        rec_id = str(rec_row["id"])

        for disc in output.discrepancies:
            self._supabase.table("reconciliation_discrepancies").insert(
                {
                    "organization_id": org_id,
                    "reconciliation_id": rec_id,
                    "chain_id": chain_id,
                    "comparison_type": disc.comparison_type,
                    "severity": disc.severity,
                    "rule_code": disc.rule_code,
                    "message": disc.message,
                    "expected_value": disc.expected_value,
                    "actual_value": disc.actual_value,
                    "difference": disc.difference,
                    "source_doc_id": disc.source_doc_id,
                    "target_doc_id": disc.target_doc_id,
                    "review_status": "open",
                    "resolved": False,
                }
            ).execute()

        self._log_audit(
            org_id,
            actor_id,
            chain_id,
            "chain.reconciled",
            {
                "reconciliation_id": rec_id,
                "overall_status": output.overall_status,
                "discrepancies_count": len(output.discrepancies),
            },
        )
        return self.get_latest_reconciliation(org_id, chain_id)

    def get_latest_reconciliation(self, org_id: str, chain_id: str) -> ReconciliationResponse:
        self._get_chain(org_id, chain_id)
        res = (
            self._supabase.table("reconciliation_results")
            .select("*")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        )
        rows = sorted(
            list(res.data or []),
            key=lambda r: str(r.get("computed_at") or r.get("created_at") or ""),
            reverse=True,
        )
        if not rows:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No reconciliation results exist yet for this transaction.",
            )
        rec = rows[0]
        rec_id = str(rec["id"])
        summary_json = rec.get("summary_json") or {}

        disc_res = (
            self._supabase.table("reconciliation_discrepancies")
            .select("*")
            .eq("organization_id", org_id)
            .eq("reconciliation_id", rec_id)
            .execute()
        )
        discrepancies = [_disc_to_response(d) for d in (disc_res.data or [])]
        comparisons = [
            ComparisonPanel.model_validate(c)
            for c in (summary_json.get("comparisons") or [])
        ]

        return ReconciliationResponse(
            id=rec_id,
            chain_id=chain_id,
            overall_status=str(rec["overall_status"]),  # type: ignore[arg-type]
            completeness_score=float(rec.get("completeness_score") or 0),
            matched_rules_count=int(rec.get("matched_rules_count") or 0),
            failed_rules_count=int(rec.get("failed_rules_count") or 0),
            comparisons=comparisons,
            discrepancies=discrepancies,
            financial_summary=dict(summary_json.get("financial_summary") or {}),
            computed_at=str(rec.get("computed_at") or rec.get("created_at") or ""),
        )

    def update_discrepancy(
        self, org_id: str, actor_id: str, discrepancy_id: str, payload: DiscrepancyUpdate
    ) -> DiscrepancyResponse:
        existing_res = (
            self._supabase.table("reconciliation_discrepancies")
            .select("*")
            .eq("id", discrepancy_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not existing_res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Discrepancy not found in this organization.",
            )
        existing = existing_res.data[0]
        prev_status = str(existing.get("review_status") or "open")
        is_resolved = payload.review_status == "resolved"
        now_iso = datetime.now(timezone.utc).isoformat()

        upd = (
            self._supabase.table("reconciliation_discrepancies")
            .update(
                {
                    "review_status": payload.review_status,
                    "resolved": is_resolved,
                    "resolution_note": payload.note,
                    "resolved_by": actor_id if is_resolved else existing.get("resolved_by"),
                    "resolved_at": now_iso if is_resolved else existing.get("resolved_at"),
                }
            )
            .eq("id", discrepancy_id)
            .eq("organization_id", org_id)
            .execute()
        )
        self._log_audit(
            org_id,
            actor_id,
            str(existing["chain_id"]),
            "discrepancy.reviewed",
            {
                "discrepancy_id": discrepancy_id,
                "previous_status": prev_status,
                "new_status": payload.review_status,
                "explanation": payload.note,
            },
        )
        return _disc_to_response(upd.data[0])
