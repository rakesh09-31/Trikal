"""Phase J FastAPI routes: AI Business Assistant, Tool Registry, BI Analytics, Risks, Predictions & Reports."""

from fastapi import APIRouter, Depends, Query
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.ai_intelligence import (
    AiAskRequest,
    AiConversationCreate,
    AiReportCreateRequest,
    RiskActionRequest,
)
from app.services.ai_intelligence import AiIntelligenceService

router = APIRouter(tags=["ai-intelligence"])


@router.get("/ai/tools")
def list_ai_tools(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AiIntelligenceService(supabase).list_tools()


@router.get("/ai/analytics/overview")
def get_analytics_overview(
    currency: str = Query(default="INR"),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AiIntelligenceService(supabase).get_analytics_overview(membership.organization_id, currency)


@router.get("/ai/risks")
def list_risks(
    currency: str = Query(default="INR"),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AiIntelligenceService(supabase).detect_risks(membership.organization_id, currency)


@router.post("/ai/risks/{risk_id}/action")
def act_on_risk(
    risk_id: str,
    payload: RiskActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AiIntelligenceService(supabase).act_on_risk(membership.organization_id, user.user_id, membership.role, risk_id, payload)


@router.get("/ai/predictions")
def get_predictions(
    currency: str = Query(default="INR"),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AiIntelligenceService(supabase).get_predictions(membership.organization_id, currency)


@router.get("/ai/conversations")
def list_ai_conversations(
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AiIntelligenceService(supabase).list_conversations(membership.organization_id, user.user_id)


@router.post("/ai/conversations", status_code=201)
def create_ai_conversation(
    payload: AiConversationCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AiIntelligenceService(supabase).create_conversation(membership.organization_id, user.user_id, payload)


@router.get("/ai/conversations/{conv_id}/messages")
def list_ai_messages(
    conv_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AiIntelligenceService(supabase).list_messages(membership.organization_id, user.user_id, conv_id)


@router.post("/ai/conversations/{conv_id}/ask", status_code=201)
def ask_ai_assistant(
    conv_id: str,
    payload: AiAskRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AiIntelligenceService(supabase).ask(membership.organization_id, user.user_id, membership.role, conv_id, payload)


@router.get("/ai/reports")
def list_ai_reports(
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[dict]:
    return AiIntelligenceService(supabase).list_reports(membership.organization_id)


@router.post("/ai/reports", status_code=201)
def create_ai_report(
    payload: AiReportCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict:
    return AiIntelligenceService(supabase).create_report(membership.organization_id, user.user_id, payload)
