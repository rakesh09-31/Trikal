import { env } from "./env";

export interface HealthResponse {
  application: string;
  status: string;
  api_version: string;
  environment: string;
  timestamp: string;
  integrations: {
    supabase: string;
    gemini: string;
  };
}

export interface UserProfile {
  id: string;
  email: string | null;
  full_name: string | null;
  is_platform_admin?: boolean;
}

export interface OrganizationMembership {
  organization_id: string;
  organization_name: string;
  role: string;
  gstin: string | null;
  pan: string | null;
  address: string | null;
}

export interface MeResponse {
  user: UserProfile;
  organizations: OrganizationMembership[];
  active_organization: OrganizationMembership | null;
}

export interface BootstrapOrganizationPayload {
  organization_name: string;
  full_name?: string;
  gstin?: string;
  pan?: string;
  address?: string;
}

export interface BootstrapOrganizationResponse {
  created: boolean;
  organization: OrganizationMembership;
  user: UserProfile;
}

export type ChainStatus =
  | "draft"
  | "active"
  | "awaiting_documents"
  | "under_reconciliation"
  | "disputed"
  | "completed"
  | "archived";

export interface Counterparty {
  id: string;
  organization_id: string;
  name: string;
  company_name: string | null;
  email: string | null;
  phone: string | null;
  address: string | null;
  gstin: string | null;
  payment_terms_days: number;
  is_archived: boolean;
  transaction_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface CounterpartyPayload {
  name: string;
  company_name?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  gstin?: string | null;
  payment_terms_days?: number;
  is_archived?: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ChainBuyerSummary {
  id: string;
  name: string;
  company_name: string | null;
  email: string | null;
  phone: string | null;
  gstin: string | null;
}

export interface TransactionChain {
  id: string;
  organization_id: string;
  chain_code: string;
  counterparty_id: string | null;
  buyer: ChainBuyerSummary | null;
  title: string;
  description: string | null;
  transaction_date: string | null;
  expected_amount: number | null;
  currency: string;
  status: ChainStatus;
  created_by: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ChainCreatePayload {
  counterparty_id: string;
  title: string;
  description?: string | null;
  transaction_date: string;
  expected_amount?: number | null;
  currency?: string;
  status?: ChainStatus;
}

export interface ChainUpdatePayload {
  counterparty_id?: string;
  title?: string;
  description?: string | null;
  transaction_date?: string;
  expected_amount?: number | null;
  currency?: string;
  status?: ChainStatus;
}

export type DocumentCategory =
  | "purchase_order"
  | "delivery_challan"
  | "acceptance_record"
  | "invoice"
  | "payment_record"
  | "other";

export interface DocumentItem {
  id: string;
  organization_id: string;
  chain_id: string | null;
  chain_code: string | null;
  chain_title: string | null;
  doc_type: DocumentCategory | string;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  status: string;
  verification_status: string;
  document_number: string | null;
  uploaded_by: string;
  created_at: string | null;
  updated_at: string | null;
  signed_url: string | null;
  signed_url_expires_in: number | null;
}

export interface CategoryCoverageItem {
  category: DocumentCategory;
  count: number;
  state: "missing" | "uploaded" | "multiple";
}

export interface PaginatedDocuments extends PaginatedResponse<DocumentItem> {
  coverage: CategoryCoverageItem[];
}

export interface SignedDownloadResponse {
  document_id: string;
  file_name: string;
  mime_type: string;
  download_url: string;
  expires_in: number;
}

export interface ExtractedLineItem {
  line_index: number;
  sku_or_code: string | null;
  description: string;
  hsn_sac: string | null;
  quantity: number;
  unit: string | null;
  unit_price: number;
  tax_rate: number;
  line_total: number;
}

export interface ExtractedFieldTrace {
  field_name: string;
  field_value: string | null;
  page_number: number | null;
  source_snippet: string | null;
  confidence: number | null;
  is_corrected: boolean;
}

export interface ExtractionJob {
  id: string;
  document_id: string;
  status: string;
  provider: string;
  model_name: string | null;
  extraction_method: string | null;
  page_count: number;
  detected_doc_type: string | null;
  classification_confidence: number | null;
  is_cached: boolean;
  warnings: string[];
  missing_fields: string[];
  error_message: string | null;
  created_at: string | null;
}

export interface DocumentExtraction {
  document_id: string;
  document_status: string;
  verification_status: string;
  doc_type: string;
  detected_doc_type: string | null;
  classification_confidence: number | null;
  latest_job: ExtractionJob | null;
  fields: Record<string, unknown>;
  field_traces: ExtractedFieldTrace[];
  line_items: ExtractedLineItem[];
  warnings: string[];
  missing_fields: string[];
  history: ExtractionJob[];
  ocr_preview: string | null;
  verified_at: string | null;
  verification_note: string | null;
}

export type LinkType = "fulfills" | "accepts" | "bills" | "settles";
export type LinkStatus = "confirmed" | "suggested" | "rejected";
export type DiscrepancySeverity = "critical" | "high" | "medium" | "informational";
export type DiscrepancyReviewStatus = "open" | "reviewed" | "resolved";

export interface GraphNode {
  id: string;
  doc_type: string;
  document_number: string | null;
  document_date: string | null;
  file_name: string;
  amount: number | null;
  quantity: number | null;
  currency: string;
  verification_status: string;
  status: string;
  is_missing_placeholder: boolean;
}

export interface EvidenceLink {
  id: string;
  chain_id: string;
  source_document_id: string;
  target_document_id: string;
  link_type: LinkType;
  status: LinkStatus;
  confidence: number | null;
  reasons: string[];
  created_at: string | null;
  reviewed_at: string | null;
}

export interface EvidenceGraphResponse {
  chain_id: string;
  chain_code: string;
  nodes: GraphNode[];
  links: EvidenceLink[];
  missing_categories: string[];
}

export interface ComparisonPanel {
  key: string;
  title: string;
  source_label: string;
  target_label: string;
  expected_value: string | null;
  actual_value: string | null;
  difference: string | null;
  status: "matched" | "discrepancy" | "missing_evidence";
  summary: string;
}

export interface DiscrepancyItem {
  id: string;
  reconciliation_id: string;
  chain_id: string;
  comparison_type: string | null;
  rule_code: string;
  severity: DiscrepancySeverity;
  message: string;
  expected_value: string | null;
  actual_value: string | null;
  difference: string | null;
  source_doc_id: string | null;
  target_doc_id: string | null;
  review_status: DiscrepancyReviewStatus;
  resolved: boolean;
  resolution_note: string | null;
  resolved_at: string | null;
}

export interface ReconciliationResult {
  id: string;
  chain_id: string;
  overall_status: "verified" | "attention_required" | "disputed" | "incomplete_evidence";
  completeness_score: number;
  matched_rules_count: number;
  failed_rules_count: number;
  comparisons: ComparisonPanel[];
  discrepancies: DiscrepancyItem[];
  financial_summary: {
    invoice_total?: number | null;
    verified_payments?: number | null;
    outstanding_balance?: number | null;
  };
  computed_at: string | null;
}

export type InvoicePaymentStatus =
  | "unpaid"
  | "partially_paid"
  | "paid"
  | "overpaid"
  | "due_date_unknown"
  | "overdue";

export interface PaymentRecordItem {
  document_id: string;
  payment_reference: string | null;
  related_invoice_number: string | null;
  payment_date: string | null;
  amount_paid: number;
  currency: string;
  payment_method: string | null;
  verification_status: string;
  included_in_total: boolean;
  exclusion_reason: string | null;
}

export interface InvoiceReceivableItem {
  invoice_id: string;
  invoice_number: string | null;
  chain_id: string | null;
  chain_code: string | null;
  buyer_id: string | null;
  buyer_name: string | null;
  invoice_date: string | null;
  due_date: string | null;
  currency: string;
  invoice_amount: number;
  verified_payments_received: number;
  outstanding_amount: number;
  payment_status: InvoicePaymentStatus;
  is_overdue: boolean;
  days_overdue: number | null;
  last_payment_date: string | null;
  payment_count: number;
  unverified_payment_count: number;
  duplicate_payment_count: number;
  explanation: string;
  reconciliation_warnings: string[];
}

export interface InvoiceReceivableDetail extends InvoiceReceivableItem {
  payments: PaymentRecordItem[];
}

export interface ReceivablesSummary {
  total_invoiced_amount: number;
  total_verified_payments: number;
  total_outstanding_receivables: number;
  overdue_receivables: number;
  partially_paid_invoices: number;
  unpaid_invoices: number;
  paid_invoices: number;
  overpaid_invoices: number;
  overdue_invoices: number;
  due_date_unknown_invoices: number;
  total_invoices: number;
}

export interface EvidencePassportItem {
  id: string;
  report_code: string;
  chain_id: string;
  chain_code: string | null;
  file_name: string;
  file_size_bytes: number;
  generated_by: string;
  created_at: string | null;
  download_url: string | null;
  expires_in: number | null;
}

export interface BusinessProfile {
  id?: string | null;
  organization_id: string;
  company_name: string;
  logo_url?: string | null;
  description?: string | null;
  business_roles: string[];
  business_category?: string | null;
  industry?: string | null;
  sub_industry?: string | null;
  year_established?: number | null;
  registered_address?: string | null;
  operating_locations: string[];
  city?: string | null;
  state?: string | null;
  pin_code?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  website?: string | null;
  gstin?: string | null;
  cin?: string | null;
  udyam_number?: string | null;
  certifications: string[];
  products_manufactured: string[];
  products_supplied: string[];
  services_offered: string[];
  production_capacity?: string | null;
  minimum_order_quantity?: string | null;
  delivery_locations: string[];
  payment_terms?: string | null;
  verification_status?: string;
  is_discoverable: boolean;
}

export interface PublicBusinessCard {
  organization_id: string;
  company_name: string;
  description: string | null;
  business_roles: string[];
  industry: string | null;
  sub_industry: string | null;
  city: string | null;
  state: string | null;
  products_manufactured: string[];
  products_supplied: string[];
  services_offered: string[];
  certifications: string[];
  minimum_order_quantity: string | null;
  verification_status: string;
  connection_status: string | null;
  connection_id: string | null;
}

export interface BusinessConnection {
  id: string;
  requester_org_id: string;
  recipient_org_id: string;
  peer_org_id: string;
  peer_company_name: string;
  peer_industry: string | null;
  peer_location: string | null;
  direction: "outgoing" | "incoming";
  relationship_tag: string;
  note: string | null;
  status: "pending" | "accepted" | "rejected" | "cancelled" | "blocked";
  created_at: string | null;
}

export interface IndustryItem {
  name: string;
  business_count: number;
}

export interface TeamOverview {
  members: { id: string; user_id: string; role: string; created_at: string | null }[];
  invitations: { id: string; email: string; role: string; status: string; created_at: string | null }[];
}

export type SocialPostCategory =
  | "product_showcase"
  | "new_product"
  | "manufacturing_update"
  | "business_announcement"
  | "industrial_project"
  | "requirement"
  | "achievement"
  | "event"
  | "logistics_update";

export interface SocialComment {
  id: string;
  post_id: string;
  organization_id: string;
  company_name: string;
  user_id: string;
  content: string;
  created_at: string | null;
}

export interface SocialPost {
  id: string;
  organization_id: string;
  company_name: string;
  industry: string | null;
  location: string | null;
  verification_status: string;
  author_id: string;
  category: SocialPostCategory;
  caption: string;
  hashtags: string[];
  visibility: "public" | "connections";
  media_urls: string[];
  likes_count: number;
  comments_count: number;
  liked_by_me: boolean;
  saved_by_me: boolean;
  recent_comments: SocialComment[];
  created_at: string | null;
}

export interface SocialStory {
  id: string;
  organization_id: string;
  company_name: string;
  industry: string | null;
  title: string;
  story_type: string;
  media_url: string | null;
  created_at: string | null;
}

export interface CatalogProduct {
  id: string;
  organization_id: string;
  company_name: string | null;
  verification_status: string;
  category_id: string | null;
  sku: string;
  name: string;
  description: string | null;
  industry: string | null;
  manufacturer: string | null;
  brand: string | null;
  unit: string;
  minimum_order_quantity: number;
  available_quantity: number;
  price: number | null;
  currency: string;
  tax_rate: number;
  lead_time_days: number | null;
  image_urls: string[];
  status: "draft" | "published" | "unpublished" | "archived";
}

export interface CatalogService {
  id: string;
  organization_id: string;
  company_name: string | null;
  name: string;
  description: string | null;
  service_category: string | null;
  industry: string | null;
  pricing_model: string;
  starting_price: number | null;
  currency: string;
  coverage_area: string | null;
  delivery_timeline: string | null;
  status: "draft" | "published" | "unpublished" | "archived";
}

export interface Warehouse {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  address: string | null;
  city: string | null;
  state: string | null;
  is_active: boolean;
}

export interface InventoryBalance {
  id: string;
  product_id: string;
  product_name: string;
  product_sku: string;
  warehouse_id: string;
  warehouse_name: string;
  available_qty: number;
  reserved_qty: number;
  damaged_qty: number;
  in_transit_qty: number;
  reorder_threshold: number;
}

export interface InventorySummary {
  total_skus: number;
  total_warehouses: number;
  total_available_qty: number;
  total_reserved_qty: number;
  total_damaged_qty: number;
  low_stock_items: number;
}

export interface InventoryMovement {
  id: string;
  product_id: string;
  product_name: string | null;
  warehouse_id: string;
  target_warehouse_id: string | null;
  movement_type: string;
  quantity: number;
  previous_available: number;
  new_available: number;
  reference_note: string | null;
  actor_id: string;
  created_at: string | null;
}

export interface BusinessRequirement {
  id: string;
  organization_id: string;
  company_name?: string;
  title: string;
  description: string | null;
  industry: string | null;
  quantity: number | null;
  unit: string;
  target_budget: number | null;
  currency: string;
  delivery_location: string | null;
  deadline: string | null;
  visibility: string;
  status: string;
  created_at: string | null;
}

export interface RfqItem {
  id: string;
  organization_id: string;
  buyer_name?: string;
  rfq_code: string;
  title: string;
  description: string | null;
  industry: string | null;
  visibility: string;
  submission_deadline: string | null;
  currency: string;
  status: string;
  created_at: string | null;
}

export interface RfqComparisonRow {
  quotation_id: string;
  supplier_org_id: string;
  supplier_name: string;
  reference_number: string;
  version_number: number;
  total_amount: number;
  discount_amount: number;
  tax_amount: number;
  shipping_charges: number;
  currency: string;
  lead_time_days: number | null;
  payment_terms: string | null;
  is_shortlisted: boolean;
  status: string;
}

export interface RfqComparison {
  rfq_id: string;
  rfq_code: string;
  quotation_count: number;
  rows: RfqComparisonRow[];
  summary: { lowest_total?: number | null; highest_total?: number | null; note?: string };
}

// Phase D: Purchase Orders, Sales Orders, Amendments & Timeline
export interface OrderLineItem {
  id: string;
  purchase_order_id: string;
  description: string;
  quantity: number;
  unit: string;
  unit_price: number;
  tax_rate: number;
  line_total: number;
}

export interface SalesOrder {
  id: string;
  purchase_order_id: string;
  buyer_org_id: string;
  supplier_org_id: string;
  so_number: string;
  status: string;
  confirmed_delivery_date?: string | null;
  supplier_remarks?: string | null;
  rejection_reason?: string | null;
  accepted_at?: string | null;
  created_at?: string;
  po_number?: string;
  total_amount?: number;
  currency?: string;
  buyer_name?: string;
  purchase_order?: PurchaseOrder;
}

export interface PurchaseOrder {
  id: string;
  award_id?: string | null;
  rfq_id?: string | null;
  quotation_id?: string | null;
  buyer_org_id: string;
  supplier_org_id: string;
  po_number: string;
  currency: string;
  subtotal: number;
  discount_amount: number;
  tax_amount: number;
  shipping_charges: number;
  total_amount: number;
  payment_terms?: string | null;
  warranty_terms?: string | null;
  delivery_date?: string | null;
  delivery_location?: string | null;
  status: string;
  version_number: number;
  issued_at?: string | null;
  created_at?: string;
  buyer_name?: string;
  supplier_name?: string;
  items?: OrderLineItem[];
  sales_order?: SalesOrder | null;
}

export interface OrderAmendment {
  id: string;
  purchase_order_id: string;
  version_number: number;
  requesting_org_id: string;
  approving_org_id: string;
  reason: string;
  proposed_changes: Record<string, unknown>;
  status: "pending" | "approved" | "rejected";
  response_note?: string | null;
  requested_by?: string;
  responded_by?: string | null;
  created_at?: string;
}

export interface OrderTimelineEvent {
  id: string;
  purchase_order_id: string;
  organization_id: string;
  actor_id?: string;
  action: string;
  previous_status?: string | null;
  new_status?: string | null;
  note?: string | null;
  created_at?: string;
}

// Phase E: Production, BOMs, MRP, Batches, Stages & Internal Procurement
export interface ProductionSummary {
  total_orders: number;
  planned_orders: number;
  active_orders: number;
  delayed_orders: number;
  completed_orders: number;
  on_hold_orders: number;
  material_shortages: number;
}

export interface ProductionOrder {
  id: string;
  organization_id: string;
  production_number: string;
  sales_order_id?: string | null;
  product_id: string;
  product_name?: string;
  bom_version_id?: string | null;
  warehouse_id?: string | null;
  required_quantity: number;
  completed_quantity: number;
  rejected_quantity: number;
  priority: string;
  planned_start_date?: string | null;
  expected_completion_date?: string | null;
  status: string;
  created_at?: string;
  stages?: ProductionStage[];
  batches?: ProductionBatch[];
  events?: Array<{ id: string; action: string; previous_status?: string | null; new_status?: string | null; note?: string | null; created_at?: string }>;
  quality_handoffs?: Array<{ id: string; inspection_reference: string; status: string; quantity_submitted: number; remarks?: string | null }>;
}

export interface ProductionStage {
  id: string;
  production_order_id: string;
  stage_name: string;
  sequence_order: number;
  assigned_team?: string | null;
  status: string;
  quantity_processed: number;
  quantity_rejected: number;
  notes?: string | null;
}

export interface ProductionBatch {
  id: string;
  production_order_id: string;
  batch_number: string;
  product_id: string;
  product_name?: string;
  planned_quantity: number;
  actual_quantity: number;
  status: string;
  quality_status: string;
  assigned_team?: string | null;
}

export interface BomSummary {
  id: string;
  bom_code: string;
  name: string;
  product_id: string;
  product_name?: string;
  status: string;
  version_count: number;
  latest_version_id?: string | null;
}

export interface MaterialRequirement {
  id: string;
  production_order_id: string;
  material_product_id: string;
  material_name?: string;
  required_qty: number;
  available_qty: number;
  reserved_qty: number;
  consumed_qty: number;
  shortage_qty: number;
  unit: string;
}

export interface ProcurementRequestItem {
  id: string;
  request_reference: string;
  request_type: string;
  department?: string | null;
  production_order_id?: string | null;
  priority: string;
  status: string;
  required_date?: string | null;
  justification?: string | null;
  rejection_reason?: string | null;
  created_at?: string;
}

// Phase F: Dispatches, Shipments, Tracking & Goods Receipts
export interface DispatchRecord {
  id: string;
  dispatch_reference: string;
  purchase_order_id: string;
  supplier_org_id: string;
  buyer_org_id: string;
  status: string;
  dispatch_date?: string | null;
  expected_delivery_date?: string | null;
}

export interface ShipmentRecord {
  id: string;
  shipment_reference: string;
  dispatch_id: string;
  purchase_order_id: string;
  supplier_org_id: string;
  buyer_org_id: string;
  carrier_org_id?: string | null;
  transport_mode: string;
  tracking_number?: string | null;
  origin?: string | null;
  destination?: string | null;
  status: string;
  live_tracking_available?: boolean;
  latest_location?: { latitude: number; longitude: number; source: string; recorded_at?: string } | null;
  events?: Array<{ id: string; event_type: string; description: string; event_source: string; location_label?: string | null; created_at?: string }>;
}

export interface GoodsReceiptRecord {
  id: string;
  receipt_reference: string;
  shipment_id: string;
  purchase_order_id: string;
  buyer_org_id: string;
  supplier_org_id: string;
  status: string;
  receipt_date?: string | null;
}

// Phase G: Quality Management, Inspections, NCRs, Quarantine, CAPA & Disputes
export interface QualityDashboard {
  total_inspections: number;
  pending_inspections: number;
  failed_inspections: number;
  open_ncrs: number;
  critical_ncrs: number;
  quarantined_quantity: number;
  open_capas: number;
  open_disputes: number;
}

export interface QualityPlan {
  id: string;
  plan_code: string;
  name: string;
  inspection_stage: string;
  is_active: boolean;
  version_count: number;
}

export interface QualityInspection {
  id: string;
  inspection_reference: string;
  inspection_type: string;
  status: string;
  inspection_date?: string;
  notes?: string | null;
}

export interface NcrRecord {
  id: string;
  ncr_number: string;
  title: string;
  severity: string;
  affected_quantity: number;
  status: string;
}

export interface QuarantineRecord {
  id: string;
  product_id: string;
  warehouse_id: string;
  quantity: number;
  status: string;
  reason: string;
}

export interface CapaRecord {
  id: string;
  capa_reference: string;
  capa_type: string;
  problem_description: string;
  priority: string;
  status: string;
}

export interface QualityDispute {
  id: string;
  dispute_reference: string;
  category: string;
  description: string;
  status: string;
  resolution_type?: string | null;
}

// Phase H: Financial Management, GST Invoicing, AR/AP, Payments & Adjustments
export interface FinancialInvoice {
  id: string;
  invoice_number: string;
  invoice_type: string;
  seller_org_id: string;
  buyer_org_id: string;
  currency: string;
  total_amount: number;
  verified_paid: number;
  outstanding_amount: number;
  disputed_amount: number;
  undisputed_amount: number;
  payment_status: string;
  aging_bucket: string;
  status: string;
  due_date?: string | null;
}

export interface LedgerSummary {
  currency: string;
  invoice_count: number;
  total_invoiced: number;
  total_verified_paid: number;
  total_outstanding: number;
  total_overdue: number;
  total_disputed: number;
  aging: Record<string, number>;
  invoices: FinancialInvoice[];
}

export interface FinancialPayment {
  id: string;
  payment_reference: string;
  invoice_id?: string | null;
  amount: number;
  currency: string;
  payment_method: string;
  transaction_reference?: string | null;
  status: string;
  payment_date?: string;
}

export interface AdjustmentNote {
  id: string;
  note_number: string;
  note_type: string;
  invoice_id: string;
  amount: number;
  currency: string;
  reason: string;
  status: string;
}

export interface FinancialReminder {
  id: string;
  invoice_id: string;
  channel: string;
  reminder_date: string;
  delivery_status: string;
}

// Phase I: Collaboration, Messaging, Tasks, Approvals & Notifications
export interface BusinessConversation {
  id: string;
  conversation_type: string;
  title: string;
  owner_org_id: string;
  last_message_at?: string | null;
}

export interface BusinessMessage {
  id: string;
  conversation_id: string;
  sender_id: string;
  body: string;
  is_edited: boolean;
  created_at?: string;
}

export interface BusinessTask {
  id: string;
  task_reference: string;
  title: string;
  category: string;
  priority: string;
  status: string;
  due_date?: string | null;
  is_overdue?: boolean;
}

export interface BusinessApproval {
  id: string;
  approval_reference: string;
  approval_type: string;
  title: string;
  amount?: number | null;
  required_role: string;
  current_step: number;
  total_steps: number;
  status: string;
}

export interface BusinessNotification {
  id: string;
  event_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at?: string;
}

export interface BusinessActivityEvent {
  id: string;
  event_type: string;
  description: string;
  created_at?: string;
}

// Phase J: AI Assistant, BI Analytics, Risks & Predictions
export interface AiRiskFinding {
  id: string;
  risk_category: string;
  severity: string;
  title: string;
  description: string;
  detection_rule: string;
  suggested_action?: string | null;
  status: string;
}

export interface AiPrediction {
  metric: string;
  status: string;
  sample_size: number;
  method: string;
  value?: number;
  message?: string;
  limitations?: string;
}

export interface AiConversation {
  id: string;
  title: string;
  created_at?: string;
}

export interface AiMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: string[];
  created_at?: string;
}

export interface AnalyticsOverview {
  currency: string;
  generated_at: string;
  financial: {
    total_receivables: number;
    total_payables: number;
    overdue_receivables: number;
    verified_received: number;
    disputed_amount: number;
  };
  inventory: { total_skus: number; low_stock_items: number; total_available_qty: number };
  production: { total_orders: number; active_orders: number; delayed_orders: number; material_shortages: number };
  logistics: { total_shipments: number; in_transit: number; delivered: number; delayed: number };
  quality: { total_inspections: number; failed_inspections: number; open_ncrs: number; quarantined_quantity: number };
  collaboration: { pending_approvals: number; overdue_tasks: number };
  data_note: string;
}

// Phase K: Complete Evidence Traceability & Versioned Passports
export interface EvidenceNode {
  id: string;
  evidence_category: string;
  source_module: string;
  source_record_type: string;
  source_record_id: string;
  title: string;
  verification_status: string;
  provenance: string;
  is_ai_generated: boolean;
  file_hash?: string | null;
  event_timestamp?: string | null;
}

export interface EvidenceCompleteness {
  chain_id: string;
  completeness_percent: number;
  applicable_categories: number;
  verified_categories: number;
  formula: string;
  categories: Array<{ category: string; status: string; available: number; verified: number; reason?: string }>;
  note: string;
}

export interface PassportSnapshot {
  id: string;
  passport_code: string;
  version_number: number;
  schema_version: string;
  completeness_percent: number;
  pdf_sha256: string;
  created_at?: string;
}

// Industrial B2B Marketplace & E-Commerce
export interface MarketplaceProduct {
  id: string;
  organization_id: string;
  sku?: string;
  seller_name: string;
  seller_city?: string | null;
  seller_state?: string | null;
  seller_location?: string | null;
  seller_verification_status?: string | null;
  seller_logo_url?: string | null;
  seller_gstin?: string | null;
  brand?: string | null;
  manufacturer?: string | null;
  category_name?: string;
  name: string;
  description?: string | null;
  industry?: string | null;
  material_type?: string | null;
  specifications?: Record<string, unknown>;
  delivery_locations?: string[];
  tax_rate?: number;
  price?: number | null;
  currency: string;
  available_quantity: number;
  minimum_order_quantity?: number;
  lead_time_days?: number | null;
  unit: string;
  purchase_method: "direct_purchase" | "rfq" | "both";
  image_urls?: string[];
  is_demo?: boolean;
}

export interface AdminMarketplaceAnalytics {
  total_companies: number;
  active_companies: number;
  demo_companies: number;
  total_products: number;
  total_active_products: number;
  products_by_category: Array<{ category: string; count: number }>;
  total_demo_orders: number;
  total_rfqs: number;
  recently_added_products: Array<{
    id: string;
    name: string;
    company_name: string;
    category: string;
    price: number | null;
    status: string;
    created_at: string;
  }>;
}

export interface AdminMarketplaceProduct extends MarketplaceProduct {
  sku: string;
  status: "draft" | "published" | "unpublished" | "archived";
  company_name: string;
  company_active: boolean;
  tax_rate: number;
  created_at: string;
}

export interface AdminMarketplaceCompany {
  id: string;
  name: string;
  username?: string | null;
  gstin?: string | null;
  is_demo: boolean;
  is_active: boolean;
  industry: string;
  verification_status: string;
  city?: string | null;
  state?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  logo_url?: string | null;
  product_count: number;
  active_product_count: number;
  order_activity_count: number;
  created_at: string;
}

export interface CartItem {
  id: string;
  product_id: string;
  product_name: string;
  image_url?: string | null;
  seller_org_id: string;
  seller_name: string;
  unit_price: number;
  tax_rate: number;
  available_quantity: number;
  quantity: number;
  line_subtotal: number;
  line_tax: number;
  line_total: number;
  currency: string;
}

export interface CartSummary {
  cart_id: string;
  items: CartItem[];
  subtotal: number;
  tax_total: number;
  estimated_total: number;
  currency: string;
}

export interface DeliveryAddress {
  id: string;
  label: string;
  recipient_name: string;
  phone: string;
  street_address: string;
  city: string;
  state: string;
  pin_code: string;
  country: string;
  is_default: boolean;
}

export interface DashboardSummary {
  total_buyers: number;
  total_transactions: number;
  active_transactions: number;
  completed_transactions: number;
  attention_required_transactions: number;
}

export class ApiError extends Error {
  status?: number;
  code?: string;

  constructor(message: string, status?: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      sp.set(key, String(value));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

const DEFAULT_REQUEST_TIMEOUT_MS = 15000;

async function requestJson<T>(
  path: string,
  init?: RequestInit,
  accessToken?: string,
  organizationId?: string,
  timeoutMs: number = DEFAULT_REQUEST_TIMEOUT_MS
): Promise<T> {
  const url = `${env.apiBaseUrl}${path.startsWith("/") ? path : `/${path}`}`;
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(init?.body ? { "Content-Type": "application/json" } : {}),
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    ...(organizationId ? { "X-Organization-Id": organizationId } : {}),
  };

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);
  const signal = init?.signal ?? controller.signal;

  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      signal,
      headers: {
        ...headers,
        ...(init?.headers as Record<string, string> | undefined),
      },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(
        `Request timed out after ${Math.round(timeoutMs / 1000)}s while contacting ${url}. Please try again.`,
        408,
        "REQUEST_TIMEOUT"
      );
    }
    const detail = err instanceof Error ? err.message : "Network request failed";
    throw new ApiError(
      `Unable to reach backend at ${url} (${detail}). Ensure FastAPI is running and CORS allows this origin.`
    );
  } finally {
    window.clearTimeout(timeoutId);
  }

  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    let code: string | undefined;
    try {
      const payload = (await response.json()) as {
        error?: { message?: string; code?: string };
      };
      if (payload.error?.message) message = payload.error.message;
      if (payload.error?.code) code = payload.error.code;
    } catch {
      // Ignore non-JSON error body
    }
    throw new ApiError(message, response.status, code);
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: () => requestJson<HealthResponse>("/health"),
  adminCheck: (accessToken: string) =>
    requestJson<{ is_admin: boolean; email: string | null }>("/admin/check", undefined, accessToken),
  adminDashboard: (accessToken: string) =>
    requestJson<Record<string, any>>("/admin/dashboard", undefined, accessToken),
  adminCompanies: (accessToken: string, search = "", industry = "") =>
    requestJson<any[]>(`/admin/companies${buildQuery({ search: search || undefined, industry: industry || undefined })}`, undefined, accessToken),
  adminProducts: (accessToken: string, search = "", industry = "", company = "") =>
    requestJson<any[]>(`/admin/products${buildQuery({ search: search || undefined, industry: industry || undefined, company: company || undefined })}`, undefined, accessToken),
  adminUpdateCompany: (accessToken: string, organizationId: string, payload: Record<string, unknown>) =>
    requestJson<any>(`/admin/companies/${organizationId}`, { method: "PATCH", body: JSON.stringify(payload) }, accessToken),
  adminUpdateProduct: (accessToken: string, productId: string, payload: Record<string, unknown>) =>
    requestJson<any>(`/admin/products/${productId}`, { method: "PATCH", body: JSON.stringify(payload) }, accessToken),
  adminArchiveProduct: (accessToken: string, productId: string) =>
    requestJson<any>(`/admin/products/${productId}`, { method: "DELETE" }, accessToken),
  getMe: (accessToken: string, organizationId?: string) =>
    requestJson<MeResponse>("/me", undefined, accessToken, organizationId),
  bootstrapOrganization: (
    accessToken: string,
    payload: BootstrapOrganizationPayload
  ) =>
    requestJson<BootstrapOrganizationResponse>(
      "/organizations/bootstrap",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken
    ),

  // Dashboard
  getDashboardSummary: (accessToken: string, organizationId?: string) =>
    requestJson<DashboardSummary>("/dashboard/summary", undefined, accessToken, organizationId),

  // Buyers / Counterparties
  listCounterparties: (
    accessToken: string,
    params: {
      search?: string;
      include_archived?: boolean;
      has_gstin?: boolean;
      page?: number;
      page_size?: number;
    } = {},
    organizationId?: string
  ) =>
    requestJson<PaginatedResponse<Counterparty>>(
      `/counterparties${buildQuery(params)}`,
      undefined,
      accessToken,
      organizationId
    ),
  createCounterparty: (
    accessToken: string,
    payload: CounterpartyPayload,
    organizationId?: string
  ) =>
    requestJson<Counterparty>(
      "/counterparties",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  updateCounterparty: (
    accessToken: string,
    buyerId: string,
    payload: Partial<CounterpartyPayload>,
    organizationId?: string
  ) =>
    requestJson<Counterparty>(
      `/counterparties/${buyerId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  deleteCounterparty: (accessToken: string, buyerId: string, organizationId?: string) =>
    requestJson<{ deleted: boolean; id: string }>(
      `/counterparties/${buyerId}`,
      { method: "DELETE" },
      accessToken,
      organizationId
    ),

  // Transaction Chains
  listChains: (
    accessToken: string,
    params: {
      search?: string;
      status?: ChainStatus | "";
      counterparty_id?: string;
      include_archived?: boolean;
      sort_by?: "created_at" | "transaction_date";
      sort_dir?: "asc" | "desc";
      page?: number;
      page_size?: number;
    } = {},
    organizationId?: string
  ) =>
    requestJson<PaginatedResponse<TransactionChain>>(
      `/chains${buildQuery(params)}`,
      undefined,
      accessToken,
      organizationId
    ),
  getChain: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<TransactionChain>(`/chains/${chainId}`, undefined, accessToken, organizationId),
  createChain: (accessToken: string, payload: ChainCreatePayload, organizationId?: string) =>
    requestJson<TransactionChain>(
      "/chains",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  updateChain: (
    accessToken: string,
    chainId: string,
    payload: ChainUpdatePayload,
    organizationId?: string
  ) =>
    requestJson<TransactionChain>(
      `/chains/${chainId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  archiveChain: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<TransactionChain>(
      `/chains/${chainId}`,
      { method: "DELETE" },
      accessToken,
      organizationId
    ),

  // Documents
  listDocuments: (
    accessToken: string,
    params: {
      chain_id?: string;
      category?: DocumentCategory | "";
      search?: string;
      page?: number;
      page_size?: number;
    } = {},
    organizationId?: string
  ) =>
    requestJson<PaginatedDocuments>(
      `/documents${buildQuery(params)}`,
      undefined,
      accessToken,
      organizationId
    ),
  getDocument: (accessToken: string, documentId: string, organizationId?: string) =>
    requestJson<DocumentItem>(`/documents/${documentId}`, undefined, accessToken, organizationId),
  getDocumentDownloadUrl: (accessToken: string, documentId: string, organizationId?: string) =>
    requestJson<SignedDownloadResponse>(
      `/documents/${documentId}/download`,
      undefined,
      accessToken,
      organizationId
    ),
  deleteDocument: (accessToken: string, documentId: string, organizationId?: string) =>
    requestJson<{ deleted: boolean; id: string }>(
      `/documents/${documentId}`,
      { method: "DELETE" },
      accessToken,
      organizationId
    ),
  uploadDocument: (
    accessToken: string,
    payload: { chain_id: string; category: DocumentCategory; file: File },
    onProgress?: (percent: number) => void,
    organizationId?: string
  ): Promise<DocumentItem> =>
    new Promise((resolve, reject) => {
      const formData = new FormData();
      formData.append("chain_id", payload.chain_id);
      formData.append("category", payload.category);
      formData.append("file", payload.file);

      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${env.apiBaseUrl}/documents/upload`);
      xhr.setRequestHeader("Authorization", `Bearer ${accessToken}`);
      xhr.setRequestHeader("Accept", "application/json");
      if (organizationId) {
        xhr.setRequestHeader("X-Organization-Id", organizationId);
      }

      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };

      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as DocumentItem);
          } catch {
            reject(new ApiError("Invalid server response after upload.", xhr.status));
          }
          return;
        }
        let message = `Upload failed with HTTP ${xhr.status}`;
        let code: string | undefined;
        try {
          const parsed = JSON.parse(xhr.responseText) as {
            error?: { message?: string; code?: string };
          };
          if (parsed.error?.message) message = parsed.error.message;
          if (parsed.error?.code) code = parsed.error.code;
        } catch {
          // ignore
        }
        reject(new ApiError(message, xhr.status, code));
      };

      xhr.onerror = () => {
        reject(new ApiError("Network error while uploading document."));
      };

      xhr.send(formData);
    }),

  // Phase 5: Extraction & Verification
  getExtraction: (accessToken: string, documentId: string, organizationId?: string) =>
    requestJson<DocumentExtraction>(
      `/documents/${documentId}/extraction`,
      undefined,
      accessToken,
      organizationId
    ),
  extractDocument: (accessToken: string, documentId: string, organizationId?: string) =>
    requestJson<DocumentExtraction>(
      `/documents/${documentId}/extract`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  reprocessDocument: (accessToken: string, documentId: string, organizationId?: string) =>
    requestJson<DocumentExtraction>(
      `/documents/${documentId}/reprocess`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  patchExtraction: (
    accessToken: string,
    documentId: string,
    payload: {
      detected_doc_type?: DocumentCategory;
      fields?: Record<string, unknown>;
      line_items?: ExtractedLineItem[];
      note?: string;
    },
    organizationId?: string
  ) =>
    requestJson<DocumentExtraction>(
      `/documents/${documentId}/extraction`,
      { method: "PATCH", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  verifyDocument: (
    accessToken: string,
    documentId: string,
    payload: { note?: string; confirmed_doc_type?: DocumentCategory } = {},
    organizationId?: string
  ) =>
    requestJson<DocumentExtraction>(
      `/documents/${documentId}/verify`,
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  rejectDocument: (
    accessToken: string,
    documentId: string,
    payload: { note?: string } = {},
    organizationId?: string
  ) =>
    requestJson<DocumentExtraction>(
      `/documents/${documentId}/reject`,
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),

  // Phase 6: Evidence Graph & Reconciliation
  getEvidenceGraph: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<EvidenceGraphResponse>(
      `/chains/${chainId}/evidence-graph`,
      undefined,
      accessToken,
      organizationId
    ),
  createEvidenceLink: (
    accessToken: string,
    chainId: string,
    payload: {
      source_document_id: string;
      target_document_id: string;
      link_type: LinkType;
      status?: LinkStatus;
    },
    organizationId?: string
  ) =>
    requestJson<EvidenceLink>(
      `/chains/${chainId}/evidence-links`,
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  updateEvidenceLink: (
    accessToken: string,
    linkId: string,
    payload: { status: LinkStatus; explanation?: string },
    organizationId?: string
  ) =>
    requestJson<EvidenceLink>(
      `/evidence-links/${linkId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  deleteEvidenceLink: (accessToken: string, linkId: string, organizationId?: string) =>
    requestJson<{ deleted: boolean; id: string }>(
      `/evidence-links/${linkId}`,
      { method: "DELETE" },
      accessToken,
      organizationId
    ),
  matchDocuments: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<EvidenceLink[]>(
      `/chains/${chainId}/match-documents`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  reconcileChain: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<ReconciliationResult>(
      `/chains/${chainId}/reconcile`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  getReconciliation: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<ReconciliationResult>(
      `/chains/${chainId}/reconciliation`,
      undefined,
      accessToken,
      organizationId
    ),
  updateDiscrepancy: (
    accessToken: string,
    discrepancyId: string,
    payload: { review_status: DiscrepancyReviewStatus; note: string },
    organizationId?: string
  ) =>
    requestJson<DiscrepancyItem>(
      `/discrepancies/${discrepancyId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),

  // Phase 7: Receivables & Evidence Passports
  getReceivablesSummary: (accessToken: string, organizationId?: string) =>
    requestJson<ReceivablesSummary>("/receivables/summary", undefined, accessToken, organizationId),
  listReceivableInvoices: (
    accessToken: string,
    params: {
      search?: string;
      payment_status?: string;
      overdue_only?: boolean;
      chain_id?: string;
      sort_by?: "outstanding_amount" | "invoice_date" | "due_date";
      sort_dir?: "asc" | "desc";
    } = {},
    organizationId?: string
  ) =>
    requestJson<InvoiceReceivableItem[]>(
      `/receivables/invoices${buildQuery(params)}`,
      undefined,
      accessToken,
      organizationId
    ),
  getReceivableInvoice: (accessToken: string, invoiceId: string, organizationId?: string) =>
    requestJson<InvoiceReceivableDetail>(
      `/receivables/invoices/${invoiceId}`,
      undefined,
      accessToken,
      organizationId
    ),
  generateEvidencePassport: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<EvidencePassportItem>(
      `/chains/${chainId}/evidence-passport`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  listEvidencePassports: (accessToken: string, chainId?: string, organizationId?: string) =>
    requestJson<EvidencePassportItem[]>(
      `/evidence-passports${buildQuery({ chain_id: chainId })}`,
      undefined,
      accessToken,
      organizationId
    ),
  downloadEvidencePassport: (accessToken: string, reportId: string, organizationId?: string) =>
    requestJson<EvidencePassportItem>(
      `/evidence-passports/${reportId}/download`,
      undefined,
      accessToken,
      organizationId
    ),

  // Phase A: Business Profile, Team & Industry Network
  getOrgProfile: (accessToken: string, organizationId?: string) =>
    requestJson<BusinessProfile>("/organization/profile", undefined, accessToken, organizationId),
  saveOrgProfile: (accessToken: string, payload: Partial<BusinessProfile>, organizationId?: string) =>
    requestJson<BusinessProfile>(
      "/organization/profile",
      { method: "PUT", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  getOrgTeam: (accessToken: string, organizationId?: string) =>
    requestJson<TeamOverview>("/organization/members", undefined, accessToken, organizationId),
  inviteTeamMember: (
    accessToken: string,
    payload: { email: string; role: string },
    organizationId?: string
  ) =>
    requestJson<{ id: string; email: string; role: string; status: string }>(
      "/organization/members/invite",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  updateMemberRole: (
    accessToken: string,
    memberId: string,
    role: string,
    organizationId?: string
  ) =>
    requestJson<{ id: string; user_id: string; role: string }>(
      `/organization/members/${memberId}`,
      { method: "PATCH", body: JSON.stringify({ role }) },
      accessToken,
      organizationId
    ),
  removeMember: (accessToken: string, memberId: string, organizationId?: string) =>
    requestJson<{ deleted: boolean; id: string }>(
      `/organization/members/${memberId}`,
      { method: "DELETE" },
      accessToken,
      organizationId
    ),
  listIndustries: (accessToken: string, organizationId?: string) =>
    requestJson<IndustryItem[]>("/network/industries", undefined, accessToken, organizationId),
  discoverBusinesses: (
    accessToken: string,
    params: { search?: string; industry?: string; business_role?: string; state?: string; city?: string } = {},
    organizationId?: string
  ) =>
    requestJson<PublicBusinessCard[]>(
      `/network/businesses${buildQuery(params)}`,
      undefined,
      accessToken,
      organizationId
    ),
  listConnections: (accessToken: string, organizationId?: string) =>
    requestJson<BusinessConnection[]>("/network/connections", undefined, accessToken, organizationId),
  sendConnection: (
    accessToken: string,
    payload: { recipient_org_id: string; relationship_tag: string; note?: string },
    organizationId?: string
  ) =>
    requestJson<BusinessConnection>(
      "/network/connections",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  updateConnection: (
    accessToken: string,
    connectionId: string,
    payload: { status: string; relationship_tag?: string },
    organizationId?: string
  ) =>
    requestJson<BusinessConnection>(
      `/network/connections/${connectionId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  deleteConnection: (accessToken: string, connectionId: string, organizationId?: string) =>
    requestJson<{ deleted: boolean; id: string }>(
      `/network/connections/${connectionId}`,
      { method: "DELETE" },
      accessToken,
      organizationId
    ),

  // Social Feed & Stories
  getSocialFeed: (
    accessToken: string,
    params: { tab?: "for_you" | "following" | "industries" | "products" | "updates"; search?: string } = {},
    organizationId?: string
  ) =>
    requestJson<SocialPost[]>(`/social/feed${buildQuery(params)}`, undefined, accessToken, organizationId),
  createSocialPost: (
    accessToken: string,
    payload: {
      category: SocialPostCategory;
      caption: string;
      hashtags?: string[];
      location?: string;
      industry?: string;
      visibility?: "public" | "connections";
      media_urls?: string[];
    },
    organizationId?: string
  ) =>
    requestJson<SocialPost>(
      "/social/posts",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  togglePostLike: (accessToken: string, postId: string, organizationId?: string) =>
    requestJson<{ liked: boolean; likes_count: number }>(
      `/social/posts/${postId}/like`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  togglePostSave: (accessToken: string, postId: string, organizationId?: string) =>
    requestJson<{ saved: boolean }>(
      `/social/posts/${postId}/save`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  addPostComment: (accessToken: string, postId: string, content: string, organizationId?: string) =>
    requestJson<SocialComment>(
      `/social/posts/${postId}/comments`,
      { method: "POST", body: JSON.stringify({ content }) },
      accessToken,
      organizationId
    ),
  deleteSocialPost: (accessToken: string, postId: string, organizationId?: string) =>
    requestJson<{ deleted: boolean; id: string }>(
      `/social/posts/${postId}`,
      { method: "DELETE" },
      accessToken,
      organizationId
    ),
  listStories: (accessToken: string, organizationId?: string) =>
    requestJson<SocialStory[]>("/social/stories", undefined, accessToken, organizationId),
  createStory: (
    accessToken: string,
    payload: { title: string; story_type: string; media_url?: string },
    organizationId?: string
  ) =>
    requestJson<SocialStory>(
      "/social/stories",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),

  // Phase B: Products, Services, Warehouses & Inventory
  listProducts: (
    accessToken: string,
    params: { mine_only?: boolean; search?: string; industry?: string } = {},
    organizationId?: string
  ) =>
    requestJson<CatalogProduct[]>(`/products${buildQuery(params)}`, undefined, accessToken, organizationId),
  createProduct: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<CatalogProduct>("/products", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  updateProduct: (accessToken: string, productId: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<CatalogProduct>(`/products/${productId}`, { method: "PATCH", body: JSON.stringify(payload) }, accessToken, organizationId),
  archiveProduct: (accessToken: string, productId: string, organizationId?: string) =>
    requestJson<CatalogProduct>(`/products/${productId}`, { method: "DELETE" }, accessToken, organizationId),
  listServices: (
    accessToken: string,
    params: { mine_only?: boolean; search?: string; industry?: string } = {},
    organizationId?: string
  ) =>
    requestJson<CatalogService[]>(`/services${buildQuery(params)}`, undefined, accessToken, organizationId),
  createService: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<CatalogService>("/services", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  listWarehouses: (accessToken: string, organizationId?: string) =>
    requestJson<Warehouse[]>("/warehouses", undefined, accessToken, organizationId),
  createWarehouse: (accessToken: string, payload: { code: string; name: string; city?: string; state?: string }, organizationId?: string) =>
    requestJson<Warehouse>("/warehouses", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  getInventorySummary: (accessToken: string, organizationId?: string) =>
    requestJson<InventorySummary>("/inventory/summary", undefined, accessToken, organizationId),
  listInventory: (accessToken: string, organizationId?: string) =>
    requestJson<InventoryBalance[]>("/inventory", undefined, accessToken, organizationId),
  listInventoryMovements: (accessToken: string, organizationId?: string) =>
    requestJson<InventoryMovement[]>("/inventory/movements", undefined, accessToken, organizationId),
  stockOp: (
    accessToken: string,
    op: "receive" | "dispatch" | "reserve" | "release",
    payload: { product_id: string; warehouse_id: string; quantity: number; reference_note?: string },
    organizationId?: string
  ) =>
    requestJson<Record<string, number>>(
      `/inventory/${op}`,
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),

  // Phase C: Requirements, RFQs & Quotations
  listRequirements: (accessToken: string, params: { mine_only?: boolean; search?: string } = {}, organizationId?: string) =>
    requestJson<BusinessRequirement[]>(`/requirements${buildQuery(params)}`, undefined, accessToken, organizationId),
  createRequirement: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<BusinessRequirement>("/requirements", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  publishRequirement: (accessToken: string, reqId: string, organizationId?: string) =>
    requestJson<BusinessRequirement>(`/requirements/${reqId}/publish`, { method: "POST" }, accessToken, organizationId),
  listRfqs: (accessToken: string, params: { mine_only?: boolean } = {}, organizationId?: string) =>
    requestJson<RfqItem[]>(`/rfqs${buildQuery(params)}`, undefined, accessToken, organizationId),
  createRfq: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<RfqItem>("/rfqs", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  publishRfq: (accessToken: string, rfqId: string, organizationId?: string) =>
    requestJson<RfqItem>(`/rfqs/${rfqId}/publish`, { method: "POST" }, accessToken, organizationId),
  submitQuotation: (accessToken: string, rfqId: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<Record<string, unknown>>(`/rfqs/${rfqId}/quotations`, { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  getRfqComparison: (accessToken: string, rfqId: string, organizationId?: string) =>
    requestJson<RfqComparison>(`/rfqs/${rfqId}/comparison`, undefined, accessToken, organizationId),
  toggleShortlist: (accessToken: string, quotationId: string, shortlist: boolean, organizationId?: string) =>
    requestJson<Record<string, unknown>>(`/quotations/${quotationId}/shortlist`, { method: shortlist ? "POST" : "DELETE" }, accessToken, organizationId),
  awardRfq: (accessToken: string, rfqId: string, quotationId: string, note?: string, organizationId?: string) =>
    requestJson<Record<string, unknown>>(`/rfqs/${rfqId}/award`, { method: "POST", body: JSON.stringify({ quotation_id: quotationId, award_note: note }) }, accessToken, organizationId),

  // Phase D: Purchase Orders, Sales Orders, Amendments & Timeline
  listPurchaseOrders: (accessToken: string, organizationId?: string) =>
    requestJson<PurchaseOrder[]>("/purchase-orders", undefined, accessToken, organizationId),
  createPoFromAward: (accessToken: string, awardId: string, organizationId?: string) =>
    requestJson<PurchaseOrder>(
      `/purchase-orders/from-award/${awardId}`,
      { method: "POST" },
      accessToken,
      organizationId
    ),
  getPurchaseOrder: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<PurchaseOrder>(`/purchase-orders/${orderId}`, undefined, accessToken, organizationId),
  issuePo: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<PurchaseOrder>(`/purchase-orders/${orderId}/issue`, { method: "POST" }, accessToken, organizationId),
  cancelPo: (accessToken: string, orderId: string, reason: string, organizationId?: string) =>
    requestJson<PurchaseOrder>(
      `/purchase-orders/${orderId}/cancel`,
      { method: "POST", body: JSON.stringify({ reason }) },
      accessToken,
      organizationId
    ),
  listSalesOrders: (accessToken: string, organizationId?: string) =>
    requestJson<SalesOrder[]>("/sales-orders", undefined, accessToken, organizationId),
  getSalesOrder: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<SalesOrder>(`/sales-orders/${orderId}`, undefined, accessToken, organizationId),
  acceptSo: (
    accessToken: string,
    orderId: string,
    payload: { confirmed_delivery_date?: string; supplier_remarks?: string } = {},
    organizationId?: string
  ) =>
    requestJson<SalesOrder>(
      `/sales-orders/${orderId}/accept`,
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  rejectSo: (accessToken: string, orderId: string, reason: string, organizationId?: string) =>
    requestJson<SalesOrder>(
      `/sales-orders/${orderId}/reject`,
      { method: "POST", body: JSON.stringify({ reason }) },
      accessToken,
      organizationId
    ),
  requestAmendment: (
    accessToken: string,
    orderId: string,
    payload: { reason: string; proposed_changes: Record<string, unknown> },
    organizationId?: string
  ) =>
    requestJson<OrderAmendment>(
      `/orders/${orderId}/amendments`,
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  listAmendments: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<OrderAmendment[]>(`/orders/${orderId}/amendments`, undefined, accessToken, organizationId),
  approveAmendment: (accessToken: string, amendmentId: string, note?: string, organizationId?: string) =>
    requestJson<OrderAmendment>(
      `/amendments/${amendmentId}/approve`,
      { method: "POST", body: JSON.stringify({ note }) },
      accessToken,
      organizationId
    ),
  rejectAmendment: (accessToken: string, amendmentId: string, note?: string, organizationId?: string) =>
    requestJson<OrderAmendment>(
      `/amendments/${amendmentId}/reject`,
      { method: "POST", body: JSON.stringify({ note }) },
      accessToken,
      organizationId
    ),
  getOrderTimeline: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<OrderTimelineEvent[]>(`/orders/${orderId}/timeline`, undefined, accessToken, organizationId),

  // Phase E: Production, BOMs, MRP, Batches, Stages & Internal Procurement
  getProductionSummary: (accessToken: string, organizationId?: string) =>
    requestJson<ProductionSummary>("/production/summary", undefined, accessToken, organizationId),
  listProductionOrders: (accessToken: string, organizationId?: string) =>
    requestJson<ProductionOrder[]>("/production/orders", undefined, accessToken, organizationId),
  getProductionOrder: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<ProductionOrder>(`/production/orders/${orderId}`, undefined, accessToken, organizationId),
  createProductionOrder: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<ProductionOrder>("/production/orders", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  startProductionOrder: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<ProductionOrder>(`/production/orders/${orderId}/start`, { method: "POST" }, accessToken, organizationId),
  completeProductionOrder: (accessToken: string, orderId: string, payload: Record<string, unknown> = {}, organizationId?: string) =>
    requestJson<ProductionOrder>(`/production/orders/${orderId}/complete`, { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  holdProductionOrder: (accessToken: string, orderId: string, reason: string, organizationId?: string) =>
    requestJson<ProductionOrder>(`/production/orders/${orderId}/hold`, { method: "POST", body: JSON.stringify({ reason }) }, accessToken, organizationId),
  listBoms: (accessToken: string, organizationId?: string) =>
    requestJson<BomSummary[]>("/production/boms", undefined, accessToken, organizationId),
  createBom: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<BomSummary>("/production/boms", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  getOrderMaterials: (accessToken: string, orderId: string, organizationId?: string) =>
    requestJson<MaterialRequirement[]>(`/production/orders/${orderId}/materials`, undefined, accessToken, organizationId),
  listProductionBatches: (accessToken: string, organizationId?: string) =>
    requestJson<ProductionBatch[]>("/production/batches", undefined, accessToken, organizationId),
  createProductionBatch: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<ProductionBatch>("/production/batches", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  createQualityHandoff: (accessToken: string, orderId: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<Record<string, unknown>>(`/production/orders/${orderId}/quality-handoff`, { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  listProcurementRequests: (accessToken: string, organizationId?: string) =>
    requestJson<ProcurementRequestItem[]>("/procurement/requests", undefined, accessToken, organizationId),
  createProcurementRequest: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<ProcurementRequestItem>("/procurement/requests", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  submitProcurementRequest: (accessToken: string, reqId: string, organizationId?: string) =>
    requestJson<ProcurementRequestItem>(`/procurement/requests/${reqId}/submit`, { method: "POST" }, accessToken, organizationId),
  approveProcurementRequest: (accessToken: string, reqId: string, organizationId?: string) =>
    requestJson<ProcurementRequestItem>(`/procurement/requests/${reqId}/approve`, { method: "POST" }, accessToken, organizationId),
  rejectProcurementRequest: (accessToken: string, reqId: string, reason: string, organizationId?: string) =>
    requestJson<ProcurementRequestItem>(`/procurement/requests/${reqId}/reject`, { method: "POST", body: JSON.stringify({ reason }) }, accessToken, organizationId),

  // Phase F: Dispatches, Shipments, Tracking & Goods Receipts
  listDispatches: (accessToken: string, organizationId?: string) =>
    requestJson<DispatchRecord[]>("/logistics/dispatches", undefined, accessToken, organizationId),
  packDispatch: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<DispatchRecord>(`/logistics/dispatches/${id}/pack`, { method: "POST" }, accessToken, organizationId),
  sendDispatch: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<DispatchRecord>(`/logistics/dispatches/${id}/dispatch`, { method: "POST" }, accessToken, organizationId),
  listShipments: (accessToken: string, organizationId?: string) =>
    requestJson<ShipmentRecord[]>("/logistics/shipments", undefined, accessToken, organizationId),
  getShipmentTracking: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<ShipmentRecord>(`/logistics/shipments/${id}/tracking`, undefined, accessToken, organizationId),
  acceptShipment: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<ShipmentRecord>(`/logistics/shipments/${id}/accept`, { method: "POST" }, accessToken, organizationId),
  addShipmentEvent: (accessToken: string, id: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<Record<string, unknown>>(`/logistics/shipments/${id}/events`, { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  listGoodsReceipts: (accessToken: string, organizationId?: string) =>
    requestJson<GoodsReceiptRecord[]>("/goods-receipts", undefined, accessToken, organizationId),
  confirmGoodsReceipt: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<GoodsReceiptRecord>(`/goods-receipts/${id}/confirm`, { method: "POST" }, accessToken, organizationId),
  rejectGoodsReceipt: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<GoodsReceiptRecord>(`/goods-receipts/${id}/reject`, { method: "POST" }, accessToken, organizationId),

  // Phase G: Quality Management
  getQualityDashboard: (accessToken: string, organizationId?: string) =>
    requestJson<QualityDashboard>("/quality/dashboard", undefined, accessToken, organizationId),
  listQualityPlans: (accessToken: string, organizationId?: string) =>
    requestJson<QualityPlan[]>("/quality/plans", undefined, accessToken, organizationId),
  createQualityPlan: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<QualityPlan>("/quality/plans", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  listInspections: (accessToken: string, organizationId?: string) =>
    requestJson<QualityInspection[]>("/quality/inspections", undefined, accessToken, organizationId),
  createInspection: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<QualityInspection>("/quality/inspections", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  approveInspection: (accessToken: string, id: string, decision: "passed" | "conditional" | "failed", reason?: string, organizationId?: string) =>
    requestJson<QualityInspection>(`/quality/inspections/${id}/approve`, { method: "POST", body: JSON.stringify({ decision, reason }) }, accessToken, organizationId),
  listNcrs: (accessToken: string, organizationId?: string) =>
    requestJson<NcrRecord[]>("/quality/ncrs", undefined, accessToken, organizationId),
  createNcr: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<NcrRecord>("/quality/ncrs", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  closeNcr: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<NcrRecord>(`/quality/ncrs/${id}/close`, { method: "POST" }, accessToken, organizationId),
  listQuarantines: (accessToken: string, organizationId?: string) =>
    requestJson<QuarantineRecord[]>("/quality/quarantines", undefined, accessToken, organizationId),
  releaseQuarantine: (accessToken: string, id: string, reason: string, organizationId?: string) =>
    requestJson<QuarantineRecord>(`/quality/quarantines/${id}/release`, { method: "POST", body: JSON.stringify({ reason }) }, accessToken, organizationId),
  listCapas: (accessToken: string, organizationId?: string) =>
    requestJson<CapaRecord[]>("/quality/capas", undefined, accessToken, organizationId),
  verifyCapa: (accessToken: string, id: string, effective: boolean, notes?: string, organizationId?: string) =>
    requestJson<CapaRecord>(`/quality/capas/${id}/verify`, { method: "POST", body: JSON.stringify({ effective, notes }) }, accessToken, organizationId),
  listDisputes: (accessToken: string, organizationId?: string) =>
    requestJson<QualityDispute[]>("/quality/disputes", undefined, accessToken, organizationId),
  escalateDispute: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<QualityDispute>(`/quality/disputes/${id}/escalate`, { method: "POST" }, accessToken, organizationId),

  // Phase H: Financial Management
  listFinancialInvoices: (accessToken: string, organizationId?: string) =>
    requestJson<FinancialInvoice[]>("/finance/invoices", undefined, accessToken, organizationId),
  approveFinancialInvoice: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<FinancialInvoice>(`/finance/invoices/${id}/approve`, { method: "POST" }, accessToken, organizationId),
  getArSummary: (accessToken: string, currency = "INR", organizationId?: string) =>
    requestJson<LedgerSummary>(`/finance/receivables/summary?currency=${encodeURIComponent(currency)}`, undefined, accessToken, organizationId),
  getApSummary: (accessToken: string, currency = "INR", organizationId?: string) =>
    requestJson<LedgerSummary>(`/finance/payables/summary?currency=${encodeURIComponent(currency)}`, undefined, accessToken, organizationId),
  listFinancialPayments: (accessToken: string, organizationId?: string) =>
    requestJson<FinancialPayment[]>("/finance/payments", undefined, accessToken, organizationId),
  verifyFinancialPayment: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<FinancialPayment>(`/finance/payments/${id}/verify`, { method: "POST" }, accessToken, organizationId),
  reverseFinancialPayment: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<FinancialPayment>(`/finance/payments/${id}/reverse`, { method: "POST" }, accessToken, organizationId),
  listAdjustments: (accessToken: string, organizationId?: string) =>
    requestJson<AdjustmentNote[]>("/finance/adjustments", undefined, accessToken, organizationId),
  approveAdjustment: (accessToken: string, id: string, organizationId?: string) =>
    requestJson<AdjustmentNote>(`/finance/adjustments/${id}/approve`, { method: "POST" }, accessToken, organizationId),
  listReminders: (accessToken: string, organizationId?: string) =>
    requestJson<FinancialReminder[]>("/finance/reminders", undefined, accessToken, organizationId),

  // Phase I: Collaboration
  listConversations: (accessToken: string, organizationId?: string) =>
    requestJson<BusinessConversation[]>("/collaboration/conversations", undefined, accessToken, organizationId),
  createConversation: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<BusinessConversation>("/collaboration/conversations", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  listMessages: (accessToken: string, convId: string, organizationId?: string) =>
    requestJson<BusinessMessage[]>(`/collaboration/conversations/${convId}/messages`, undefined, accessToken, organizationId),
  sendMessage: (accessToken: string, convId: string, body: string, organizationId?: string) =>
    requestJson<BusinessMessage>(`/collaboration/conversations/${convId}/messages`, { method: "POST", body: JSON.stringify({ body }) }, accessToken, organizationId),
  listTasks: (accessToken: string, organizationId?: string) =>
    requestJson<BusinessTask[]>("/collaboration/tasks", undefined, accessToken, organizationId),
  createTask: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<BusinessTask>("/collaboration/tasks", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  updateTask: (accessToken: string, id: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<BusinessTask>(`/collaboration/tasks/${id}`, { method: "PATCH", body: JSON.stringify(payload) }, accessToken, organizationId),
  listApprovals: (accessToken: string, organizationId?: string) =>
    requestJson<BusinessApproval[]>("/collaboration/approvals", undefined, accessToken, organizationId),
  approveRequest: (accessToken: string, id: string, notes?: string, organizationId?: string) =>
    requestJson<BusinessApproval>(`/collaboration/approvals/${id}/approve`, { method: "POST", body: JSON.stringify({ notes }) }, accessToken, organizationId),
  listNotifications: (accessToken: string) =>
    requestJson<BusinessNotification[]>("/collaboration/notifications", undefined, accessToken),
  markAllNotificationsRead: (accessToken: string) =>
    requestJson<{ updated: number }>("/collaboration/notifications/read-all", { method: "POST" }, accessToken),
  listActivity: (accessToken: string, organizationId?: string) =>
    requestJson<BusinessActivityEvent[]>("/collaboration/activity", undefined, accessToken, organizationId),

  // Phase J: AI Intelligence
  getAnalyticsOverview: (accessToken: string, currency = "INR", organizationId?: string) =>
    requestJson<AnalyticsOverview>(`/ai/analytics/overview?currency=${encodeURIComponent(currency)}`, undefined, accessToken, organizationId),
  listAiRisks: (accessToken: string, currency = "INR", organizationId?: string) =>
    requestJson<AiRiskFinding[]>(`/ai/risks?currency=${encodeURIComponent(currency)}`, undefined, accessToken, organizationId),
  actOnRisk: (accessToken: string, id: string, action: "acknowledge" | "dismiss" | "resolve", reason?: string, organizationId?: string) =>
    requestJson<AiRiskFinding>(`/ai/risks/${id}/action`, { method: "POST", body: JSON.stringify({ action, reason }) }, accessToken, organizationId),
  getAiPredictions: (accessToken: string, currency = "INR", organizationId?: string) =>
    requestJson<AiPrediction[]>(`/ai/predictions?currency=${encodeURIComponent(currency)}`, undefined, accessToken, organizationId),
  listAiConversations: (accessToken: string, organizationId?: string) =>
    requestJson<AiConversation[]>("/ai/conversations", undefined, accessToken, organizationId),
  createAiConversation: (accessToken: string, title: string, organizationId?: string) =>
    requestJson<AiConversation>("/ai/conversations", { method: "POST", body: JSON.stringify({ title }) }, accessToken, organizationId),
  listAiMessages: (accessToken: string, convId: string, organizationId?: string) =>
    requestJson<AiMessage[]>(`/ai/conversations/${convId}/messages`, undefined, accessToken, organizationId),
  askAiAssistant: (accessToken: string, convId: string, question: string, currency = "INR", organizationId?: string) =>
    requestJson<AiMessage>(`/ai/conversations/${convId}/ask`, { method: "POST", body: JSON.stringify({ question, currency }) }, accessToken, organizationId),

  // Phase K: Complete Evidence Traceability
  listTraceabilityNodes: (accessToken: string, chainId?: string, organizationId?: string) =>
    requestJson<EvidenceNode[]>(`/traceability/nodes${chainId ? `?chain_id=${encodeURIComponent(chainId)}` : ""}`, undefined, accessToken, organizationId),
  getEvidenceCompleteness: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<EvidenceCompleteness>(`/traceability/chains/${chainId}/completeness`, undefined, accessToken, organizationId),
  getTraceabilityTimeline: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<EvidenceNode[]>(`/traceability/chains/${chainId}/timeline`, undefined, accessToken, organizationId),
  generatePassportSnapshot: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<PassportSnapshot>(`/traceability/chains/${chainId}/passports`, { method: "POST" }, accessToken, organizationId),
  listPassportSnapshots: (accessToken: string, chainId: string, organizationId?: string) =>
    requestJson<PassportSnapshot[]>(`/traceability/chains/${chainId}/passports`, undefined, accessToken, organizationId),

  // Marketplace & E-Commerce
  listMarketplaceProducts: (
    accessToken: string,
    params: {
      search?: string;
      industry?: string;
      purchase_method?: string;
      sort?: string;
      brand?: string;
      location?: string;
      in_stock?: boolean;
      min_price?: number;
      max_price?: number;
    } = {},
    organizationId?: string
  ) =>
    requestJson<MarketplaceProduct[]>(`/marketplace/products${buildQuery(params)}`, undefined, accessToken, organizationId),
  getCart: (accessToken: string, organizationId?: string) =>
    requestJson<CartSummary>("/marketplace/cart", undefined, accessToken, organizationId),
  addToCart: (accessToken: string, productId: string, quantity: number, organizationId?: string) =>
    requestJson<CartSummary>("/marketplace/cart/items", { method: "POST", body: JSON.stringify({ product_id: productId, quantity }) }, accessToken, organizationId),
  updateCartItem: (accessToken: string, itemId: string, quantity: number, organizationId?: string) =>
    requestJson<CartSummary>(`/marketplace/cart/items/${itemId}`, { method: "PATCH", body: JSON.stringify({ quantity }) }, accessToken, organizationId),
  removeCartItem: (accessToken: string, itemId: string, organizationId?: string) =>
    requestJson<CartSummary>(`/marketplace/cart/items/${itemId}`, { method: "DELETE" }, accessToken, organizationId),
  clearCart: (accessToken: string, organizationId?: string) =>
    requestJson<CartSummary>("/marketplace/cart", { method: "DELETE" }, accessToken, organizationId),
  listDeliveryAddresses: (accessToken: string, organizationId?: string) =>
    requestJson<DeliveryAddress[]>("/marketplace/addresses", undefined, accessToken, organizationId),
  createDeliveryAddress: (accessToken: string, payload: Record<string, unknown>, organizationId?: string) =>
    requestJson<DeliveryAddress>("/marketplace/addresses", { method: "POST", body: JSON.stringify(payload) }, accessToken, organizationId),
  marketplaceCheckout: (accessToken: string, payload: { delivery_address_id: string; requested_delivery_date?: string; notes?: string }, organizationId?: string) =>
    requestJson<{ checkout_reference: string; orders: Array<{ po_number: string; so_number: string; total_amount: number }>; payment_status: string }>(
      "/marketplace/checkout",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),
  submitMarketplaceRfq: (accessToken: string, payload: { product_id: string; quantity: number; specifications?: string; delivery_location?: string }, organizationId?: string) =>
    requestJson<{ rfq_id: string; rfq_number: string; status: string }>(
      "/marketplace/rfq",
      { method: "POST", body: JSON.stringify(payload) },
      accessToken,
      organizationId
    ),

  // Platform Admin Marketplace
  getAdminMarketplaceAnalytics: (token: string) =>
    requestJson<AdminMarketplaceAnalytics>("/admin/marketplace/analytics", undefined, token),
  listAdminMarketplaceProducts: (
    token: string,
    params?: { search?: string; category?: string; organization_id?: string; status?: string }
  ) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.category) qs.set("category", params.category);
    if (params?.organization_id) qs.set("organization_id", params.organization_id);
    if (params?.status) qs.set("status", params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<AdminMarketplaceProduct[]>(`/admin/marketplace/products${suffix}`, undefined, token);
  },
  createAdminMarketplaceProduct: (token: string, body: Record<string, unknown>) =>
    requestJson<AdminMarketplaceProduct>("/admin/marketplace/products", {
      method: "POST",
      body: JSON.stringify(body),
    }, token),
  updateAdminMarketplaceProduct: (token: string, productId: string, body: Record<string, unknown>) =>
    requestJson<AdminMarketplaceProduct>(`/admin/marketplace/products/${productId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }, token),
  deleteAdminMarketplaceProduct: (token: string, productId: string) =>
    requestJson<{ id: string; result: string }>(`/admin/marketplace/products/${productId}`, {
      method: "DELETE",
    }, token),
  uploadAdminProductImage: async (token: string, file: File): Promise<{ path: string; public_url: string }> => {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch(`${env.apiBaseUrl}/admin/marketplace/upload-image`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error?.message || "Image upload failed");
    return data as { path: string; public_url: string };
  },
  listAdminMarketplaceCompanies: (token: string, params?: { industry?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.industry) qs.set("industry", params.industry);
    if (params?.search) qs.set("search", params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<AdminMarketplaceCompany[]>(`/admin/marketplace/companies${suffix}`, undefined, token);
  },
  updateAdminCompanyStatus: (token: string, organizationId: string, is_active: boolean, reason?: string) =>
    requestJson<{ id: string; is_active: boolean }>(`/admin/marketplace/companies/${organizationId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active, reason }),
    }, token),
};
