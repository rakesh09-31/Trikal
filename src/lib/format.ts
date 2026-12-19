import type { ChainStatus, DocumentCategory } from "@/lib/api";

export const DOCUMENT_CATEGORY_OPTIONS: { value: DocumentCategory; label: string }[] = [
  { value: "purchase_order", label: "Purchase Order" },
  { value: "delivery_challan", label: "Delivery Challan" },
  { value: "acceptance_record", label: "Acceptance Record" },
  { value: "invoice", label: "Invoice" },
  { value: "payment_record", label: "Payment Record" },
  { value: "other", label: "Other Supporting Document" },
];

export function formatDocumentCategory(category: string): string {
  return DOCUMENT_CATEGORY_OPTIONS.find((c) => c.value === category)?.label ?? category;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const CHAIN_STATUS_OPTIONS: { value: ChainStatus; label: string }[] = [
  { value: "draft", label: "Draft" },
  { value: "active", label: "Active" },
  { value: "awaiting_documents", label: "Awaiting Documents" },
  { value: "under_reconciliation", label: "Under Reconciliation" },
  { value: "disputed", label: "Disputed" },
  { value: "completed", label: "Completed" },
  { value: "archived", label: "Archived" },
];

export function formatChainStatus(status: ChainStatus): string {
  return CHAIN_STATUS_OPTIONS.find((s) => s.value === status)?.label ?? status;
}

export function chainStatusVariant(
  status: ChainStatus
): "default" | "success" | "warning" | "critical" | "navy" {
  switch (status) {
    case "completed":
      return "success";
    case "active":
      return "navy";
    case "awaiting_documents":
    case "under_reconciliation":
      return "warning";
    case "disputed":
      return "critical";
    default:
      return "default";
  }
}

export function formatCurrency(amount: number | null | undefined, currency = "INR"): string {
  if (amount === null || amount === undefined) return "—";
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(amount);
  } catch {
    return `${currency} ${amount.toFixed(2)}`;
  }
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}
