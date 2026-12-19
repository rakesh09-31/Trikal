"""Transaction chain service with concurrency-safe TR-0001 code generation."""

import logging
import math
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.domain import (
    ChainBuyerSummary,
    ChainCreate,
    ChainResponse,
    ChainStatus,
    ChainUpdate,
    DashboardSummaryResponse,
    PaginatedChains,
)

logger = logging.getLogger("tracex.chains")

ATTENTION_STATUSES = {"awaiting_documents", "under_reconciliation", "disputed"}


class ChainService:
    """Organization-scoped CRUD and summary service for transaction chains."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _buyers_map(self, org_id: str) -> dict[str, ChainBuyerSummary]:
        res = (
            self._supabase.table("counterparties")
            .select("id, name, company_name, email, phone, gstin")
            .eq("organization_id", org_id)
            .execute()
        )
        mapping: dict[str, ChainBuyerSummary] = {}
        for row in res.data or []:
            bid = str(row["id"])
            mapping[bid] = ChainBuyerSummary(
                id=bid,
                name=str(row["name"]),
                company_name=row.get("company_name"),
                email=row.get("email"),
                phone=row.get("phone"),
                gstin=row.get("gstin"),
            )
        return mapping

    def _verify_buyer_ownership(self, org_id: str, buyer_id: str) -> ChainBuyerSummary:
        res = (
            self._supabase.table("counterparties")
            .select("id, name, company_name, email, phone, gstin, is_archived")
            .eq("id", buyer_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected buyer does not exist in your organization.",
            )
        row = res.data[0]
        return ChainBuyerSummary(
            id=str(row["id"]),
            name=str(row["name"]),
            company_name=row.get("company_name"),
            email=row.get("email"),
            phone=row.get("phone"),
            gstin=row.get("gstin"),
        )

    def _allocate_chain_code(self, org_id: str) -> str:
        """Allocate a concurrency-safe unique code via PostgreSQL RPC next_chain_code."""
        rpc_res = self._supabase.rpc("next_chain_code", {"p_org_id": org_id}).execute()
        if not rpc_res.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to allocate unique transaction code.",
            )
        return str(rpc_res.data)

    def _to_response(
        self, row: dict[str, Any], buyer: ChainBuyerSummary | None = None
    ) -> ChainResponse:
        expected = row.get("expected_amount")
        return ChainResponse(
            id=str(row["id"]),
            organization_id=str(row["organization_id"]),
            chain_code=str(row["chain_code"]),
            counterparty_id=str(row["counterparty_id"]) if row.get("counterparty_id") else None,
            buyer=buyer,
            title=str(row["title"]),
            description=row.get("description"),
            transaction_date=str(row["transaction_date"]) if row.get("transaction_date") else None,
            expected_amount=float(expected) if expected is not None else None,
            currency=str(row.get("currency") or "INR"),
            status=str(row["status"]),  # type: ignore[arg-type]
            created_by=str(row["created_by"]) if row.get("created_by") else None,
            created_at=str(row["created_at"]) if row.get("created_at") else None,
            updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
        )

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

    def list_chains(
        self,
        org_id: str,
        search: str | None = None,
        chain_status: ChainStatus | None = None,
        counterparty_id: str | None = None,
        include_archived: bool = False,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedChains:
        res = (
            self._supabase.table("transaction_chains")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        )
        rows: list[dict[str, Any]] = list(res.data or [])
        buyers = self._buyers_map(org_id)

        if chain_status:
            rows = [r for r in rows if str(r.get("status")) == chain_status]
        elif not include_archived:
            rows = [r for r in rows if str(r.get("status")) != "archived"]

        if counterparty_id:
            rows = [r for r in rows if str(r.get("counterparty_id") or "") == counterparty_id]

        if search and search.strip():
            needle = search.strip().lower()
            filtered: list[dict[str, Any]] = []
            for r in rows:
                b = buyers.get(str(r.get("counterparty_id") or ""))
                buyer_text = f"{b.name} {b.company_name or ''}".lower() if b else ""
                if (
                    needle in str(r.get("chain_code") or "").lower()
                    or needle in str(r.get("title") or "").lower()
                    or needle in buyer_text
                ):
                    filtered.append(r)
            rows = filtered

        reverse = sort_dir.lower() != "asc"
        if sort_by == "transaction_date":
            rows.sort(key=lambda r: str(r.get("transaction_date") or ""), reverse=reverse)
        else:
            rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=reverse)

        total = len(rows)
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        start = (page - 1) * page_size
        page_rows = rows[start : start + page_size]

        items = [
            self._to_response(r, buyers.get(str(r.get("counterparty_id") or "")))
            for r in page_rows
        ]
        return PaginatedChains(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_chain(self, org_id: str, chain_id: str) -> ChainResponse:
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
                detail="Transaction not found in this organization.",
            )
        row = res.data[0]
        buyer: ChainBuyerSummary | None = None
        if row.get("counterparty_id"):
            buyers = self._buyers_map(org_id)
            buyer = buyers.get(str(row["counterparty_id"]))
        return self._to_response(row, buyer)

    def create_chain(self, org_id: str, actor_id: str, payload: ChainCreate) -> ChainResponse:
        buyer = self._verify_buyer_ownership(org_id, payload.counterparty_id)
        chain_code = self._allocate_chain_code(org_id)

        insert_data: dict[str, Any] = {
            "organization_id": org_id,
            "counterparty_id": buyer.id,
            "chain_code": chain_code,
            "title": payload.title,
            "description": payload.description,
            "transaction_date": payload.transaction_date.isoformat(),
            "expected_amount": float(payload.expected_amount) if payload.expected_amount is not None else None,
            "currency": payload.currency,
            "status": payload.status,
            "created_by": actor_id,
        }
        res = self._supabase.table("transaction_chains").insert(insert_data).execute()
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create transaction chain.",
            )
        row = res.data[0]
        chain_id = str(row["id"])
        self._log_audit(
            org_id,
            actor_id,
            chain_id,
            "chain.created",
            {"chain_code": chain_code, "counterparty_id": buyer.id, "title": payload.title},
        )
        return self._to_response(row, buyer)

    def update_chain(
        self, org_id: str, actor_id: str, chain_id: str, payload: ChainUpdate
    ) -> ChainResponse:
        existing = self.get_chain(org_id, chain_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return existing

        if "counterparty_id" in updates and updates["counterparty_id"] is not None:
            self._verify_buyer_ownership(org_id, str(updates["counterparty_id"]))
        if "transaction_date" in updates and updates["transaction_date"] is not None:
            updates["transaction_date"] = updates["transaction_date"].isoformat()
        if "expected_amount" in updates and updates["expected_amount"] is not None:
            updates["expected_amount"] = float(updates["expected_amount"])

        res = (
            self._supabase.table("transaction_chains")
            .update(updates)
            .eq("id", chain_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found in this organization.",
            )
        self._log_audit(
            org_id,
            actor_id,
            chain_id,
            "chain.updated",
            {"fields": sorted(updates.keys())},
        )
        return self.get_chain(org_id, chain_id)

    def archive_chain(self, org_id: str, actor_id: str, chain_id: str) -> ChainResponse:
        self.get_chain(org_id, chain_id)
        self._supabase.table("transaction_chains").update({"status": "archived"}).eq(
            "id", chain_id
        ).eq("organization_id", org_id).execute()
        self._log_audit(
            org_id,
            actor_id,
            chain_id,
            "chain.archived",
            {"chain_id": chain_id},
        )
        return self.get_chain(org_id, chain_id)

    def get_dashboard_summary(self, org_id: str) -> DashboardSummaryResponse:
        buyers_res = (
            self._supabase.table("counterparties")
            .select("id, is_archived")
            .eq("organization_id", org_id)
            .execute()
        )
        active_buyers = [
            b for b in (buyers_res.data or []) if not bool(b.get("is_archived", False))
        ]

        chains_res = (
            self._supabase.table("transaction_chains")
            .select("id, status")
            .eq("organization_id", org_id)
            .execute()
        )
        chains = [
            c for c in (chains_res.data or []) if str(c.get("status")) != "archived"
        ]

        return DashboardSummaryResponse(
            total_buyers=len(active_buyers),
            total_transactions=len(chains),
            active_transactions=sum(1 for c in chains if str(c.get("status")) == "active"),
            completed_transactions=sum(1 for c in chains if str(c.get("status")) == "completed"),
            attention_required_transactions=sum(
                1 for c in chains if str(c.get("status")) in ATTENTION_STATUSES
            ),
        )
