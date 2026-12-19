"""Counterparty (buyer) service scoped strictly to the verified organization."""

import logging
import math
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.domain import (
    CounterpartyCreate,
    CounterpartyResponse,
    CounterpartyUpdate,
    PaginatedCounterparties,
)

logger = logging.getLogger("tracex.counterparties")


class CounterpartyService:
    """Organization-scoped CRUD operations for buyers/counterparties."""

    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _transaction_counts_for_org(self, org_id: str) -> dict[str, int]:
        res = (
            self._supabase.table("transaction_chains")
            .select("counterparty_id")
            .eq("organization_id", org_id)
            .execute()
        )
        counts: dict[str, int] = {}
        for row in res.data or []:
            cid = row.get("counterparty_id")
            if cid:
                cid_str = str(cid)
                counts[cid_str] = counts.get(cid_str, 0) + 1
        return counts

    def _to_response(self, row: dict[str, Any], tx_count: int = 0) -> CounterpartyResponse:
        return CounterpartyResponse(
            id=str(row["id"]),
            organization_id=str(row["organization_id"]),
            name=str(row["name"]),
            company_name=row.get("company_name"),
            email=row.get("email"),
            phone=row.get("phone"),
            address=row.get("address"),
            gstin=row.get("gstin"),
            payment_terms_days=int(row.get("payment_terms_days") or 30),
            is_archived=bool(row.get("is_archived", False)),
            transaction_count=tx_count,
            created_at=str(row["created_at"]) if row.get("created_at") else None,
            updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
        )

    def _log_audit(self, org_id: str, actor_id: str, action: str, details: dict[str, Any]) -> None:
        try:
            self._supabase.table("audit_logs").insert(
                {
                    "organization_id": org_id,
                    "actor_id": actor_id,
                    "action": action,
                    "details": details,
                }
            ).execute()
        except Exception as exc:
            logger.warning("Audit log write failed for %s: %s", action, exc)

    def list_counterparties(
        self,
        org_id: str,
        search: str | None = None,
        include_archived: bool = False,
        has_gstin: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedCounterparties:
        res = (
            self._supabase.table("counterparties")
            .select("*")
            .eq("organization_id", org_id)
            .execute()
        )
        rows: list[dict[str, Any]] = list(res.data or [])

        if not include_archived:
            rows = [r for r in rows if not bool(r.get("is_archived", False))]

        if has_gstin is True:
            rows = [r for r in rows if bool((r.get("gstin") or "").strip())]
        elif has_gstin is False:
            rows = [r for r in rows if not bool((r.get("gstin") or "").strip())]

        if search and search.strip():
            needle = search.strip().lower()
            rows = [
                r
                for r in rows
                if needle in str(r.get("name") or "").lower()
                or needle in str(r.get("company_name") or "").lower()
                or needle in str(r.get("email") or "").lower()
                or needle in str(r.get("gstin") or "").lower()
            ]

        rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        total = len(rows)
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        start = (page - 1) * page_size
        page_rows = rows[start : start + page_size]

        counts = self._transaction_counts_for_org(org_id)
        items = [self._to_response(r, counts.get(str(r["id"]), 0)) for r in page_rows]

        return PaginatedCounterparties(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_counterparty(self, org_id: str, buyer_id: str) -> CounterpartyResponse:
        res = (
            self._supabase.table("counterparties")
            .select("*")
            .eq("id", buyer_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Buyer not found in this organization.",
            )
        counts = self._transaction_counts_for_org(org_id)
        return self._to_response(res.data[0], counts.get(buyer_id, 0))

    def create_counterparty(
        self, org_id: str, actor_id: str, payload: CounterpartyCreate
    ) -> CounterpartyResponse:
        insert_data = {
            "organization_id": org_id,
            "name": payload.name,
            "company_name": payload.company_name,
            "email": payload.email,
            "phone": payload.phone,
            "address": payload.address,
            "gstin": payload.gstin,
            "payment_terms_days": payload.payment_terms_days,
            "is_archived": False,
        }
        res = self._supabase.table("counterparties").insert(insert_data).execute()
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create buyer record.",
            )
        row = res.data[0]
        self._log_audit(
            org_id,
            actor_id,
            "counterparty.created",
            {"counterparty_id": str(row["id"]), "name": payload.name},
        )
        return self._to_response(row, tx_count=0)

    def update_counterparty(
        self, org_id: str, actor_id: str, buyer_id: str, payload: CounterpartyUpdate
    ) -> CounterpartyResponse:
        existing = self.get_counterparty(org_id, buyer_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return existing

        res = (
            self._supabase.table("counterparties")
            .update(updates)
            .eq("id", buyer_id)
            .eq("organization_id", org_id)
            .execute()
        )
        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Buyer not found in this organization.",
            )
        self._log_audit(
            org_id,
            actor_id,
            "counterparty.updated",
            {"counterparty_id": buyer_id, "fields": sorted(updates.keys())},
        )
        counts = self._transaction_counts_for_org(org_id)
        return self._to_response(res.data[0], counts.get(buyer_id, 0))

    def delete_counterparty(self, org_id: str, actor_id: str, buyer_id: str) -> dict[str, Any]:
        # Verify buyer belongs to org first
        self.get_counterparty(org_id, buyer_id)

        linked = (
            self._supabase.table("transaction_chains")
            .select("id")
            .eq("organization_id", org_id)
            .eq("counterparty_id", buyer_id)
            .execute()
        )
        if linked.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot delete buyer with {len(linked.data)} linked transaction(s). "
                    "Archive the buyer instead."
                ),
            )

        self._supabase.table("counterparties").delete().eq("id", buyer_id).eq(
            "organization_id", org_id
        ).execute()
        self._log_audit(
            org_id,
            actor_id,
            "counterparty.deleted",
            {"counterparty_id": buyer_id},
        )
        return {"deleted": True, "id": buyer_id}
