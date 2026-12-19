"""Pydantic schemas for TRACEX AI Instagram-inspired B2B social feed."""

from typing import Literal

from pydantic import BaseModel, Field

PostCategory = Literal[
    "product_showcase",
    "new_product",
    "manufacturing_update",
    "business_announcement",
    "industrial_project",
    "requirement",
    "achievement",
    "event",
    "logistics_update",
]

PostVisibility = Literal["public", "connections"]


class SocialPostCreate(BaseModel):
    category: PostCategory = "business_announcement"
    caption: str = Field(..., min_length=1, max_length=2200)
    hashtags: list[str] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=160)
    industry: str | None = Field(default=None, max_length=120)
    visibility: PostVisibility = "public"
    media_urls: list[str] = Field(default_factory=list)


class SocialCommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000)


class SocialCommentResponse(BaseModel):
    id: str
    post_id: str
    organization_id: str
    company_name: str
    user_id: str
    content: str
    created_at: str | None = None


class SocialPostResponse(BaseModel):
    id: str
    organization_id: str
    company_name: str
    industry: str | None = None
    location: str | None = None
    verification_status: str = "unverified"
    author_id: str
    category: PostCategory
    caption: str
    hashtags: list[str] = Field(default_factory=list)
    visibility: PostVisibility
    media_urls: list[str] = Field(default_factory=list)
    likes_count: int = 0
    comments_count: int = 0
    liked_by_me: bool = False
    saved_by_me: bool = False
    recent_comments: list[SocialCommentResponse] = Field(default_factory=list)
    created_at: str | None = None


class StoryCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    story_type: str = Field(default="business_announcement", max_length=60)
    media_url: str | None = Field(default=None, max_length=500)


class StoryResponse(BaseModel):
    id: str
    organization_id: str
    company_name: str
    industry: str | None = None
    title: str
    story_type: str
    media_url: str | None = None
    created_at: str | None = None
