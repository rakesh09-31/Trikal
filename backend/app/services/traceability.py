"""Phase K Service: Canonical Evidence Graph, Completeness Engine, SHA-256 Verification & Versioned Passport Snapshots."""

import base64
from datetime import datetime, timezone
import hashlib
import logging
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.traceability import (
    EvidenceNodeCreate,
    EvidenceRelationshipCreate,
    EvidenceRelationshipReview,
    EvidenceWaiverCreate,
    IntegrityVerifyRequest,
)
from app.services.pdf_generator import build_evidence_passport_pdf

logger = logging.getLogger("tracex.traceability")

REQUIRED_EVIDENCE_CATEGORIES = [
    "commercial",
    "order",
    "production",
    "quality",
    "logistics",
    "delivery",
    "financial",
    "approval",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check_not_viewer(role: str) -> None:
    if role == "viewer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot modify evidence records.")


class TraceabilityService:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    # ---------- Canonical Evidence Nodes ----------
    def list_nodes(self, org_id: str, chain_id: str | None = None, include_internal: bool = True) -> list[dict[str, Any]]:
        rows = (self._supabase.table("evidence_nodes").select("*").eq("organization_id", org_id).execute()).data or []
        if chain_id:
            rows = [r for r in rows if str(r.get("chain_id") or "") == chain_id]
        if not include_internal:
            rows = [r for r in rows if r.get("confidentiality") == "shared"]
        rows.sort(key=lambda r: str(r.get("event_timestamp") or r.get("created_at") or ""))
        return rows

    def register_node(self, org_id: str, actor_id: str, role: str, payload: EvidenceNodeCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        # AI-generated findings can NEVER be represented as primary verified evidence
        ver_status = "pending" if payload.is_ai_generated and payload.verification_status == "verified" else payload.verification_status
        prov = "ai_generated" if payload.is_ai_generated else payload.provenance

        existing = (
            self._supabase.table("evidence_nodes")
            .select("*")
            .eq("organization_id", org_id)
            .eq("source_module", payload.source_module)
            .eq("source_record_id", payload.source_record_id)
            .execute()
        ).data or []
        if existing:
            return existing[0]

        return (
            self._supabase.table("evidence_nodes")
            .insert(
                {
                    "organization_id": org_id,
                    "chain_id": payload.chain_id,
                    "evidence_category": payload.evidence_category.lower(),
                    "source_module": payload.source_module,
                    "source_record_type": payload.source_record_type,
                    "source_record_id": payload.source_record_id,
                    "title": payload.title.strip(),
                    "description": payload.description,
                    "verification_status": ver_status,
                    "provenance": prov,
                    "is_ai_generated": payload.is_ai_generated,
                    "confidentiality": payload.confidentiality,
                    "related_document_id": payload.related_document_id,
                    "document_version": payload.document_version,
                    "file_hash": payload.file_hash,
                    "event_timestamp": payload.event_timestamp or _now_iso(),
                    "actor_id": actor_id,
                    "metadata": payload.metadata,
                }
            )
            .execute()
        ).data[0]

    # ---------- Cross-Module Relationships ----------
    def list_relationships(self, org_id: str, chain_id: str | None = None) -> list[dict[str, Any]]:
        rows = (self._supabase.table("evidence_relationships").select("*").eq("organization_id", org_id).execute()).data or []
        if chain_id:
            rows = [r for r in rows if str(r.get("chain_id") or "") == chain_id]
        return rows

    def create_relationship(self, org_id: str, actor_id: str, role: str, payload: EvidenceRelationshipCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        # Ensure both nodes belong to this organization
        src = self._supabase.table("evidence_nodes").select("id").eq("id", payload.source_node_id).eq("organization_id", org_id).execute().data
        dst = self._supabase.table("evidence_nodes").select("id").eq("id", payload.target_node_id).eq("organization_id", org_id).execute().data
        if not src or not dst:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source or target evidence node not found.")
        return (
            self._supabase.table("evidence_relationships")
            .insert(
                {
                    "organization_id": org_id,
                    "chain_id": payload.chain_id,
                    "source_node_id": payload.source_node_id,
                    "target_node_id": payload.target_node_id,
                    "relationship_type": payload.relationship_type,
                    "status": payload.status,
                    "confidence": payload.confidence,
                    "explanation": payload.explanation,
                    "created_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def review_relationship(self, org_id: str, actor_id: str, role: str, rel_id: str, payload: EvidenceRelationshipReview) -> dict[str, Any]:
        _check_not_viewer(role)
        res = self._supabase.table("evidence_relationships").select("*").eq("id", rel_id).eq("organization_id", org_id).execute()
        if not res.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence relationship not found.")
        return (
            self._supabase.table("evidence_relationships")
            .update(
                {
                    "status": payload.status,
                    "explanation": payload.explanation or res.data[0].get("explanation"),
                    "reviewed_by": actor_id,
                    "reviewed_at": _now_iso(),
                }
            )
            .eq("id", rel_id)
            .execute()
        ).data[0]

    # ---------- Evidence Completeness & Waivers ----------
    def add_waiver(self, org_id: str, actor_id: str, role: str, chain_id: str, payload: EvidenceWaiverCreate) -> dict[str, Any]:
        _check_not_viewer(role)
        return (
            self._supabase.table("evidence_waivers")
            .insert(
                {
                    "organization_id": org_id,
                    "chain_id": chain_id,
                    "category": payload.category.lower(),
                    "reason": payload.reason,
                    "marked_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def get_completeness(self, org_id: str, chain_id: str) -> dict[str, Any]:
        nodes = [n for n in self.list_nodes(org_id, chain_id) if not n.get("is_ai_generated")]
        waivers = (
            self._supabase.table("evidence_waivers")
            .select("*")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        ).data or []
        waived_cats = {str(w["category"]).lower(): w.get("reason") for w in waivers}

        categories: list[dict[str, Any]] = []
        applicable_count = 0
        verified_count = 0

        for cat in REQUIRED_EVIDENCE_CATEGORIES:
            cat_nodes = [n for n in nodes if str(n.get("evidence_category")).lower() == cat]
            if cat in waived_cats:
                categories.append({"category": cat, "status": "not_applicable", "reason": waived_cats[cat], "available": len(cat_nodes), "verified": 0})
                continue
            applicable_count += 1
            v_cnt = sum(1 for n in cat_nodes if n.get("verification_status") == "verified")
            d_cnt = sum(1 for n in cat_nodes if n.get("verification_status") == "disputed")
            r_cnt = sum(1 for n in cat_nodes if n.get("verification_status") == "rejected")
            p_cnt = sum(1 for n in cat_nodes if n.get("verification_status") == "pending")
            if d_cnt > 0:
                cat_status = "disputed"
            elif r_cnt > 0 and v_cnt == 0:
                cat_status = "rejected"
            elif v_cnt > 0:
                cat_status = "verified"
                verified_count += 1
            elif p_cnt > 0:
                cat_status = "pending_verification"
            else:
                cat_status = "missing"
            categories.append(
                {
                    "category": cat,
                    "status": cat_status,
                    "available": len(cat_nodes),
                    "verified": v_cnt,
                    "pending": p_cnt,
                    "disputed": d_cnt,
                    "rejected": r_cnt,
                }
            )

        pct = round((verified_count / applicable_count) * 100.0, 2) if applicable_count > 0 else 0.0
        return {
            "chain_id": chain_id,
            "completeness_percent": pct,
            "applicable_categories": applicable_count,
            "verified_categories": verified_count,
            "formula": "(verified_categories / applicable_categories) * 100; AI-generated items and not_applicable categories are excluded.",
            "categories": categories,
            "note": "A missing category indicates evidence has not been supplied/verified, not that an activity never occurred.",
        }

    # ---------- End-to-End Chronological Timeline ----------
    def get_timeline(self, org_id: str, chain_id: str) -> list[dict[str, Any]]:
        nodes = self.list_nodes(org_id, chain_id)
        return [
            {
                "node_id": n["id"],
                "title": n["title"],
                "evidence_category": n["evidence_category"],
                "source_module": n["source_module"],
                "source_record_type": n["source_record_type"],
                "source_record_id": n["source_record_id"],
                "verification_status": n["verification_status"],
                "provenance": n["provenance"],
                "is_ai_generated": bool(n.get("is_ai_generated")),
                "event_timestamp": n.get("event_timestamp") or n.get("created_at"),
                "file_hash": n.get("file_hash"),
            }
            for n in nodes
        ]

    # ---------- SHA-256 Document Integrity Verification ----------
    def verify_integrity(self, payload: IntegrityVerifyRequest) -> dict[str, Any]:
        try:
            raw = base64.b64decode(payload.actual_content_base64, validate=True)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid base64 content.") from exc
        computed = hashlib.sha256(raw).hexdigest().lower()
        expected = payload.expected_sha256.strip().lower()
        return {
            "verified": computed == expected,
            "expected_sha256": expected,
            "computed_sha256": computed,
            "byte_length": len(raw),
            "guarantee_note": "SHA-256 confirms byte equality with the stored hash at verification time; it is not by itself a legal tamper-proof certificate.",
        }

    # ---------- Immutable Evidence Passport Snapshots & Comparison ----------
    def generate_passport_snapshot(self, org_id: str, actor_id: str, role: str, chain_id: str) -> dict[str, Any]:
        _check_not_viewer(role)
        chain_res = (
            self._supabase.table("transaction_chains")
            .select("*")
            .eq("id", chain_id)
            .eq("organization_id", org_id)
            .execute()
        )
        chain = chain_res.data[0] if chain_res.data else {"id": chain_id, "chain_code": chain_id[:8], "title": "Transaction Chain"}

        # Exclude internal/restricted notes from shared passport snapshot
        shared_nodes = self.list_nodes(org_id, chain_id, include_internal=False)
        rels = self.list_relationships(org_id, chain_id)
        comp = self.get_completeness(org_id, chain_id)

        existing = (
            self._supabase.table("evidence_passport_snapshots")
            .select("version_number")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        ).data or []
        next_ver = max((int(r.get("version_number") or 0) for r in existing), default=0) + 1
        code = f"PASS-{str(chain.get('chain_code') or chain_id[:6]).upper()}-V{next_ver}"

        missing_cats = [c["category"] for c in comp["categories"] if c["status"] == "missing"]
        pdf_bytes = build_evidence_passport_pdf(
            report_code=code,
            organization_name="TRACEX AI Workspace",
            chain=chain,
            buyer=None,
            documents=[{"document_number": n["title"], "category": n["evidence_category"], "verification_status": n["verification_status"], "id": n["source_record_id"]} for n in shared_nodes],
            links=[{"link_type": r["relationship_type"], "status": r["status"], "confidence": r.get("confidence")} for r in rels],
            missing_categories=missing_cats,
            reconciliation=None,
            receivables={"invoice_total": 0, "verified_paid": 0, "outstanding": 0, "payment_status": "unavailable", "payments": []},
            audit_logs=[],
        )
        pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()

        snapshot_payload = {
            "completeness_percent": comp["completeness_percent"],
            "nodes": [
                {
                    "source_module": n["source_module"],
                    "source_record_id": str(n["source_record_id"]),
                    "title": n["title"],
                    "verification_status": n["verification_status"],
                    "file_hash": n.get("file_hash"),
                }
                for n in shared_nodes
            ],
            "relationships_count": len(rels),
        }

        return (
            self._supabase.table("evidence_passport_snapshots")
            .insert(
                {
                    "organization_id": org_id,
                    "chain_id": chain_id,
                    "passport_code": code,
                    "version_number": next_ver,
                    "schema_version": "2.0",
                    "completeness_percent": comp["completeness_percent"],
                    "snapshot_payload": snapshot_payload,
                    "pdf_sha256": pdf_hash,
                    "generated_by": actor_id,
                }
            )
            .execute()
        ).data[0]

    def list_passport_snapshots(self, org_id: str, chain_id: str) -> list[dict[str, Any]]:
        rows = (
            self._supabase.table("evidence_passport_snapshots")
            .select("*")
            .eq("organization_id", org_id)
            .eq("chain_id", chain_id)
            .execute()
        ).data or []
        rows.sort(key=lambda r: int(r.get("version_number") or 0), reverse=True)
        return rows

    def compare_snapshots(self, org_id: str, snap_a_id: str, snap_b_id: str) -> dict[str, Any]:
        ra = self._supabase.table("evidence_passport_snapshots").select("*").eq("id", snap_a_id).eq("organization_id", org_id).execute().data
        rb = self._supabase.table("evidence_passport_snapshots").select("*").eq("id", snap_b_id).eq("organization_id", org_id).execute().data
        if not ra or not rb:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Passport snapshot not found.")
        a, b = ra[0], rb[0]
        nodes_a = {f"{n['source_module']}:{n['source_record_id']}": n for n in (a.get("snapshot_payload", {}).get("nodes") or [])}
        nodes_b = {f"{n['source_module']}:{n['source_record_id']}": n for n in (b.get("snapshot_payload", {}).get("nodes") or [])}

        added = [nodes_b[k] for k in nodes_b if k not in nodes_a]
        removed = [nodes_a[k] for k in nodes_a if k not in nodes_b]
        changed = [
            {"key": k, "before": nodes_a[k], "after": nodes_b[k]}
            for k in nodes_a
            if k in nodes_b and (
                nodes_a[k].get("verification_status") != nodes_b[k].get("verification_status")
                or nodes_a[k].get("file_hash") != nodes_b[k].get("file_hash")
            )
        ]
        return {
            "snapshot_a": a["passport_code"],
            "snapshot_b": b["passport_code"],
            "completeness_delta": round(float(b.get("completeness_percent") or 0) - float(a.get("completeness_percent") or 0), 2),
            "added": added,
            "removed": removed,
            "changed": changed,
        }
