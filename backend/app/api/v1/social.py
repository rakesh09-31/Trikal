"""Social feed, likes, comments, saves, and stories endpoints under /api/v1/social."""

from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from supabase import Client

from app.core.security import (
    AuthenticatedUser,
    OrganizationMembership,
    get_current_user,
    get_supabase_admin,
    require_org_membership,
)
from app.schemas.social import (
    SocialCommentCreate,
    SocialCommentResponse,
    SocialPostCreate,
    SocialPostResponse,
    StoryCreate,
    StoryResponse,
)

router = APIRouter(prefix="/social", tags=["social"])


def _org_profiles_map(supabase: Client) -> dict[str, dict[str, Any]]:
    profiles_res = supabase.table("business_profiles").select(
        "organization_id, company_name, industry, city, state, verification_status"
    ).execute()
    mapping: dict[str, dict[str, Any]] = {
        str(p["organization_id"]): p for p in (profiles_res.data or [])
    }
    orgs_res = supabase.table("organizations").select("id, name").execute()
    for o in orgs_res.data or []:
        oid = str(o["id"])
        if oid not in mapping:
            mapping[oid] = {"organization_id": oid, "company_name": o["name"], "verification_status": "unverified"}
    return mapping


def _connected_org_ids(supabase: Client, org_id: str) -> set[str]:
    connected: set[str] = {org_id}
    out_r = supabase.table("business_connections").select("recipient_org_id, status").eq("requester_org_id", org_id).execute()
    in_r = supabase.table("business_connections").select("requester_org_id, status").eq("recipient_org_id", org_id).execute()
    for r in out_r.data or []:
        if r.get("status") == "accepted":
            connected.add(str(r["recipient_org_id"]))
    for r in in_r.data or []:
        if r.get("status") == "accepted":
            connected.add(str(r["requester_org_id"]))
    return connected


def _build_post_responses(
    supabase: Client,
    rows: list[dict[str, Any]],
    user_id: str,
) -> list[SocialPostResponse]:
    profiles = _org_profiles_map(supabase)
    likes_all = list((supabase.table("social_post_likes").select("post_id, user_id").execute()).data or [])
    saves_all = list((supabase.table("social_post_saves").select("post_id, user_id").execute()).data or [])
    comments_all = list((supabase.table("social_post_comments").select("*").execute()).data or [])

    items: list[SocialPostResponse] = []
    for r in rows:
        pid = str(r["id"])
        oid = str(r["organization_id"])
        prof = profiles.get(oid, {})
        post_likes = [lk for lk in likes_all if str(lk["post_id"]) == pid]
        post_saves = [sv for sv in saves_all if str(sv["post_id"]) == pid]
        post_comments = sorted(
            [cm for cm in comments_all if str(cm["post_id"]) == pid],
            key=lambda x: str(x.get("created_at") or ""),
        )
        loc = r.get("location") or (
            ", ".join(x for x in [prof.get("city"), prof.get("state")] if x) or None
        )
        items.append(
            SocialPostResponse(
                id=pid,
                organization_id=oid,
                company_name=str(prof.get("company_name") or oid[:8]),
                industry=r.get("industry") or prof.get("industry"),
                location=loc,
                verification_status=str(prof.get("verification_status") or "unverified"),
                author_id=str(r["author_id"]),
                category=str(r.get("category") or "business_announcement"),  # type: ignore[arg-type]
                caption=str(r["caption"]),
                hashtags=list(r.get("hashtags") or []),
                visibility=str(r.get("visibility") or "public"),  # type: ignore[arg-type]
                media_urls=list(r.get("media_urls") or []),
                likes_count=len(post_likes),
                comments_count=len(post_comments),
                liked_by_me=any(str(lk["user_id"]) == user_id for lk in post_likes),
                saved_by_me=any(str(sv["user_id"]) == user_id for sv in post_saves),
                recent_comments=[
                    SocialCommentResponse(
                        id=str(c["id"]),
                        post_id=pid,
                        organization_id=str(c["organization_id"]),
                        company_name=str(profiles.get(str(c["organization_id"]), {}).get("company_name") or "Business"),
                        user_id=str(c["user_id"]),
                        content=str(c["content"]),
                        created_at=str(c["created_at"]) if c.get("created_at") else None,
                    )
                    for c in post_comments[-3:]
                ],
                created_at=str(r["created_at"]) if r.get("created_at") else None,
            )
        )
    return items


@router.get("/feed", response_model=list[SocialPostResponse])
def get_social_feed(
    tab: Literal["for_you", "following", "industries", "products", "updates"] = Query(default="for_you"),
    search: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[SocialPostResponse]:
    org_id = membership.organization_id
    connected = _connected_org_ids(supabase, org_id)
    res = supabase.table("social_posts").select("*").execute()
    rows = [
        r
        for r in (res.data or [])
        if r.get("visibility", "public") == "public" or str(r["organization_id"]) in connected
    ]

    if tab == "following":
        rows = [r for r in rows if str(r["organization_id"]) in connected]
    elif tab == "products":
        rows = [r for r in rows if r.get("category") in {"product_showcase", "new_product"}]
    elif tab == "updates":
        rows = [
            r
            for r in rows
            if r.get("category") in {"manufacturing_update", "business_announcement", "logistics_update", "achievement", "event"}
        ]

    if search and search.strip():
        needle = search.strip().lower()
        rows = [
            r
            for r in rows
            if needle in str(r.get("caption") or "").lower()
            or needle in str(r.get("industry") or "").lower()
            or any(needle in str(h).lower() for h in (r.get("hashtags") or []))
        ]

    rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
    return _build_post_responses(supabase, rows, user.user_id)


@router.post("/posts", response_model=SocialPostResponse, status_code=201)
def create_post(
    payload: SocialPostCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> SocialPostResponse:
    insert_data = {
        "organization_id": membership.organization_id,
        "author_id": user.user_id,
        "category": payload.category,
        "caption": payload.caption.strip(),
        "hashtags": [h.strip().lstrip("#") for h in payload.hashtags if h.strip()],
        "location": payload.location.strip() if payload.location else None,
        "industry": payload.industry.strip() if payload.industry else None,
        "visibility": payload.visibility,
        "media_urls": payload.media_urls,
    }
    res = supabase.table("social_posts").insert(insert_data).execute()
    return _build_post_responses(supabase, [res.data[0]], user.user_id)[0]


@router.delete("/posts/{post_id}")
def delete_post(
    post_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict[str, Any]:
    res = supabase.table("social_posts").select("*").eq("id", post_id).execute()
    if not res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    post = res.data[0]
    if str(post["organization_id"]) != membership.organization_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if str(post["author_id"]) != user.user_id and membership.role not in {"owner", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only author or admin can delete.")
    supabase.table("social_posts").delete().eq("id", post_id).execute()
    return {"deleted": True, "id": post_id}


@router.post("/posts/{post_id}/like")
def toggle_like(
    post_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    _membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict[str, Any]:
    existing = (
        supabase.table("social_post_likes")
        .select("id")
        .eq("post_id", post_id)
        .eq("user_id", user.user_id)
        .execute()
    )
    if existing.data:
        supabase.table("social_post_likes").delete().eq("id", existing.data[0]["id"]).execute()
        liked = False
    else:
        supabase.table("social_post_likes").insert({"post_id": post_id, "user_id": user.user_id}).execute()
        liked = True
    count = len((supabase.table("social_post_likes").select("id").eq("post_id", post_id).execute()).data or [])
    return {"liked": liked, "likes_count": count}


@router.post("/posts/{post_id}/save")
def toggle_save(
    post_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    _membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> dict[str, Any]:
    existing = (
        supabase.table("social_post_saves")
        .select("id")
        .eq("post_id", post_id)
        .eq("user_id", user.user_id)
        .execute()
    )
    if existing.data:
        supabase.table("social_post_saves").delete().eq("id", existing.data[0]["id"]).execute()
        saved = False
    else:
        supabase.table("social_post_saves").insert({"post_id": post_id, "user_id": user.user_id}).execute()
        saved = True
    return {"saved": saved}


@router.post("/posts/{post_id}/comments", response_model=SocialCommentResponse, status_code=201)
def add_comment(
    post_id: str,
    payload: SocialCommentCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> SocialCommentResponse:
    res = (
        supabase.table("social_post_comments")
        .insert(
            {
                "post_id": post_id,
                "organization_id": membership.organization_id,
                "user_id": user.user_id,
                "content": payload.content.strip(),
            }
        )
        .execute()
    )
    c = res.data[0]
    return SocialCommentResponse(
        id=str(c["id"]),
        post_id=post_id,
        organization_id=membership.organization_id,
        company_name=membership.organization_name,
        user_id=user.user_id,
        content=str(c["content"]),
        created_at=str(c.get("created_at") or datetime.now(timezone.utc).isoformat()),
    )


@router.get("/stories", response_model=list[StoryResponse])
def list_stories(
    _membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> list[StoryResponse]:
    profiles = _org_profiles_map(supabase)
    res = supabase.table("social_stories").select("*").execute()
    rows = sorted(list(res.data or []), key=lambda r: str(r.get("created_at") or ""), reverse=True)
    return [
        StoryResponse(
            id=str(r["id"]),
            organization_id=str(r["organization_id"]),
            company_name=str(profiles.get(str(r["organization_id"]), {}).get("company_name") or "Business"),
            industry=profiles.get(str(r["organization_id"]), {}).get("industry"),
            title=str(r["title"]),
            story_type=str(r.get("story_type") or "business_announcement"),
            media_url=r.get("media_url"),
            created_at=str(r["created_at"]) if r.get("created_at") else None,
        )
        for r in rows
    ]


@router.post("/stories", response_model=StoryResponse, status_code=201)
def create_story(
    payload: StoryCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    membership: OrganizationMembership = Depends(require_org_membership),
    supabase: Client = Depends(get_supabase_admin),
) -> StoryResponse:
    res = (
        supabase.table("social_stories")
        .insert(
            {
                "organization_id": membership.organization_id,
                "author_id": user.user_id,
                "title": payload.title.strip(),
                "story_type": payload.story_type,
                "media_url": payload.media_url,
            }
        )
        .execute()
    )
    r = res.data[0]
    return StoryResponse(
        id=str(r["id"]),
        organization_id=membership.organization_id,
        company_name=membership.organization_name,
        title=str(r["title"]),
        story_type=str(r.get("story_type") or "business_announcement"),
        media_url=r.get("media_url"),
        created_at=str(r.get("created_at") or ""),
    )
