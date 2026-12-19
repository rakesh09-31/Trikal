"""Pydantic schemas for Phase A: Business Profiles, Team Roles, and Industry Network."""

from typing import Literal

from pydantic import BaseModel, Field

OrgRole = Literal[
    "owner",
    "admin",
    "procurement_manager",
    "sales_manager",
    "operations_manager",
    "production_manager",
    "warehouse_manager",
    "logistics_manager",
    "finance_manager",
    "accounts_manager",
    "employee",
    "viewer",
]

BusinessRole = Literal[
    "manufacturer",
    "supplier",
    "vendor",
    "distributor",
    "wholesaler",
    "retailer",
    "industrial_buyer",
    "msme",
    "logistics_provider",
    "service_provider",
    "enterprise",
    "other",
]

ConnectionStatus = Literal["pending", "accepted", "rejected", "cancelled", "blocked"]
RelationshipTag = Literal[
    "supplier",
    "buyer",
    "manufacturer",
    "distributor",
    "logistics_partner",
    "partner",
]

INDUSTRY_TAXONOMY: list[str] = [
    "Manufacturing",
    "Automotive",
    "Pharmaceuticals",
    "Food Processing",
    "Textiles",
    "Chemicals",
    "Construction",
    "Electronics",
    "Electrical Equipment",
    "Agriculture",
    "Packaging",
    "Steel and Metals",
    "Machinery",
    "Plastics",
    "Logistics",
    "Engineering",
    "Renewable Energy",
    "IT and Industrial Technology",
]


class BusinessProfileUpsert(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=200)
    logo_url: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=2000)
    business_roles: list[str] = Field(default_factory=list)
    business_category: str | None = Field(default=None, max_length=120)
    industry: str | None = Field(default=None, max_length=120)
    sub_industry: str | None = Field(default=None, max_length=120)
    year_established: int | None = Field(default=None, ge=1800, le=2100)
    registered_address: str | None = Field(default=None, max_length=500)
    operating_locations: list[str] = Field(default_factory=list)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pin_code: str | None = Field(default=None, max_length=20)
    contact_email: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=300)
    gstin: str | None = Field(default=None, max_length=20)
    cin: str | None = Field(default=None, max_length=30)
    udyam_number: str | None = Field(default=None, max_length=30)
    certifications: list[str] = Field(default_factory=list)
    products_manufactured: list[str] = Field(default_factory=list)
    products_supplied: list[str] = Field(default_factory=list)
    services_offered: list[str] = Field(default_factory=list)
    production_capacity: str | None = Field(default=None, max_length=200)
    minimum_order_quantity: str | None = Field(default=None, max_length=120)
    delivery_locations: list[str] = Field(default_factory=list)
    payment_terms: str | None = Field(default=None, max_length=200)
    is_discoverable: bool = True


class BusinessProfileResponse(BusinessProfileUpsert):
    id: str | None = None
    organization_id: str
    verification_status: str = "unverified"
    created_at: str | None = None
    updated_at: str | None = None


class PublicBusinessCard(BaseModel):
    organization_id: str
    company_name: str
    logo_url: str | None = None
    description: str | None = None
    business_roles: list[str] = Field(default_factory=list)
    industry: str | None = None
    sub_industry: str | None = None
    city: str | None = None
    state: str | None = None
    products_manufactured: list[str] = Field(default_factory=list)
    products_supplied: list[str] = Field(default_factory=list)
    services_offered: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    minimum_order_quantity: str | None = None
    verification_status: str = "unverified"
    connection_status: str | None = None
    connection_id: str | None = None


class TeamMemberItem(BaseModel):
    id: str
    user_id: str
    role: OrgRole
    created_at: str | None = None


class InvitationItem(BaseModel):
    id: str
    email: str
    role: OrgRole
    status: str
    created_at: str | None = None


class TeamOverviewResponse(BaseModel):
    members: list[TeamMemberItem]
    invitations: list[InvitationItem]


class InviteMemberRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=200)
    role: OrgRole = "employee"


class UpdateMemberRoleRequest(BaseModel):
    role: OrgRole


class ConnectionCreateRequest(BaseModel):
    recipient_org_id: str
    relationship_tag: RelationshipTag = "partner"
    note: str | None = Field(default=None, max_length=500)


class ConnectionUpdateRequest(BaseModel):
    status: ConnectionStatus
    relationship_tag: RelationshipTag | None = None


class ConnectionResponse(BaseModel):
    id: str
    requester_org_id: str
    recipient_org_id: str
    peer_org_id: str
    peer_company_name: str
    peer_industry: str | None = None
    peer_location: str | None = None
    direction: Literal["outgoing", "incoming"]
    relationship_tag: str
    note: str | None = None
    status: ConnectionStatus
    created_at: str | None = None


class IndustryItem(BaseModel):
    name: str
    business_count: int = 0


class ReportOrganizationRequest(BaseModel):
    reported_org_id: str
    reason: str = Field(..., min_length=3, max_length=200)
    details: str | None = Field(default=None, max_length=1500)
