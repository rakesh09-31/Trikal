import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  IndianRupee,
  Loader2,
  Search,
  X,
} from "lucide-react";
import { apiClient, type InvoicePaymentStatus, type InvoiceReceivableItem } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

function statusBadgeVariant(status: InvoicePaymentStatus): "success" | "warning" | "critical" | "default" | "navy" {
  switch (status) {
    case "paid":
      return "success";
    case "overdue":
    case "overpaid":
      return "critical";
    case "partially_paid":
    case "due_date_unknown":
      return "warning";
    default:
      return "default";
  }
}

export function ReceivablesPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [sortBy, setSortBy] = useState<"outstanding_amount" | "invoice_date" | "due_date">(
    "outstanding_amount"
  );
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<string | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["receivables-summary", orgId],
    queryFn: () => apiClient.getReceivablesSummary(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const invoicesQuery = useQuery({
    queryKey: ["receivables-invoices", orgId, search, statusFilter, overdueOnly, sortBy, sortDir],
    queryFn: () =>
      apiClient.listReceivableInvoices(
        token,
        {
          search: search.trim() || undefined,
          payment_status: statusFilter || undefined,
          overdue_only: overdueOnly || undefined,
          sort_by: sortBy,
          sort_dir: sortDir,
        },
        orgId
      ),
    enabled: Boolean(token && orgId),
  });

  const detailQuery = useQuery({
    queryKey: ["receivable-invoice-detail", orgId, selectedInvoiceId],
    queryFn: () => apiClient.getReceivableInvoice(token, selectedInvoiceId!, orgId),
    enabled: Boolean(token && orgId && selectedInvoiceId),
  });

  const summary = summaryQuery.data;
  const invoices = invoicesQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-navy-900">Receivables</h2>
        <p className="text-sm text-slate-500">
          Deterministic invoice tracking computed strictly from verified payment records.
        </p>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Total Invoiced</CardDescription>
            <CardTitle className="text-xl font-bold text-navy-900">
              {summaryQuery.isLoading ? "…" : formatCurrency(summary?.total_invoiced_amount ?? 0)}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Verified Payments</CardDescription>
            <CardTitle className="text-xl font-bold text-emerald-700">
              {summaryQuery.isLoading ? "…" : formatCurrency(summary?.total_verified_payments ?? 0)}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Total Outstanding</CardDescription>
            <CardTitle className="text-xl font-bold text-amber-700">
              {summaryQuery.isLoading
                ? "…"
                : formatCurrency(summary?.total_outstanding_receivables ?? 0)}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Overdue Receivables</CardDescription>
            <CardTitle className="text-xl font-bold text-red-700">
              {summaryQuery.isLoading ? "…" : formatCurrency(summary?.overdue_receivables ?? 0)}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      {/* Status Breakdown Strip */}
      {summary && (
        <div className="flex flex-wrap gap-3 text-xs">
          <Badge variant="success">Paid: {summary.paid_invoices}</Badge>
          <Badge variant="warning">Partially Paid: {summary.partially_paid_invoices}</Badge>
          <Badge variant="default">Unpaid: {summary.unpaid_invoices}</Badge>
          <Badge variant="critical">Overdue: {summary.overdue_invoices}</Badge>
          <Badge variant="warning">Due Date Unknown: {summary.due_date_unknown_invoices}</Badge>
        </div>
      )}

      {/* Invoice Table */}
      <Card>
        <CardHeader className="pb-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="relative max-w-md flex-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search invoice #, buyer, or transaction code..."
                className="w-full rounded-md border border-slate-200 py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs"
              >
                <option value="">All statuses</option>
                <option value="unpaid">Unpaid</option>
                <option value="partially_paid">Partially Paid</option>
                <option value="paid">Paid</option>
                <option value="overpaid">Overpaid</option>
                <option value="overdue">Overdue</option>
                <option value="due_date_unknown">Due Date Unknown</option>
              </select>

              <label className="flex cursor-pointer items-center gap-1.5 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={overdueOnly}
                  onChange={(e) => setOverdueOnly(e.target.checked)}
                />
                Overdue only
              </label>

              <select
                value={`${sortBy}:${sortDir}`}
                onChange={(e) => {
                  const [sb, sd] = e.target.value.split(":") as [
                    "outstanding_amount" | "invoice_date" | "due_date",
                    "asc" | "desc",
                  ];
                  setSortBy(sb);
                  setSortDir(sd);
                }}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs"
              >
                <option value="outstanding_amount:desc">Highest outstanding</option>
                <option value="outstanding_amount:asc">Lowest outstanding</option>
                <option value="invoice_date:desc">Latest invoice date</option>
                <option value="due_date:asc">Earliest due date</option>
              </select>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {invoicesQuery.isLoading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
              Loading receivables...
            </div>
          ) : invoicesQuery.error ? (
            <div className="rounded-md border border-red-200 bg-red-50 p-4 text-xs text-red-800">
              {(invoicesQuery.error as Error).message}
            </div>
          ) : invoices.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-300 py-12 text-center">
              <IndianRupee className="h-8 w-8 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-navy-900">No invoices found</p>
              <p className="mt-1 text-xs text-slate-500">
                Upload and extract invoices to track receivables here.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <th className="py-3 pr-4">Invoice</th>
                    <th className="py-3 pr-4">Buyer / Chain</th>
                    <th className="py-3 pr-4">Due Date</th>
                    <th className="py-3 pr-4 text-right">Amount</th>
                    <th className="py-3 pr-4 text-right">Verified Paid</th>
                    <th className="py-3 pr-4 text-right">Outstanding</th>
                    <th className="py-3 pr-4">Status</th>
                    <th className="py-3 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invoices.map((inv: InvoiceReceivableItem) => (
                    <tr key={inv.invoice_id} className="hover:bg-slate-50/70">
                      <td className="py-3 pr-4">
                        <div className="font-medium text-navy-900">
                          {inv.invoice_number || "Unnumbered"}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {inv.invoice_date ? formatDate(inv.invoice_date) : "No date"}
                        </div>
                      </td>
                      <td className="py-3 pr-4 text-xs">
                        <div className="text-navy-900">{inv.buyer_name || "—"}</div>
                        <div className="font-mono text-slate-400">{inv.chain_code || "—"}</div>
                      </td>
                      <td className="py-3 pr-4 text-xs text-slate-600">
                        {inv.due_date ? formatDate(inv.due_date) : "Unknown"}
                      </td>
                      <td className="py-3 pr-4 text-right text-xs font-medium text-navy-900">
                        {formatCurrency(inv.invoice_amount, inv.currency)}
                      </td>
                      <td className="py-3 pr-4 text-right text-xs font-medium text-emerald-700">
                        {formatCurrency(inv.verified_payments_received, inv.currency)}
                      </td>
                      <td className="py-3 pr-4 text-right text-xs font-semibold text-amber-700">
                        {formatCurrency(inv.outstanding_amount, inv.currency)}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant={statusBadgeVariant(inv.payment_status)}>
                          {inv.payment_status.replace(/_/g, " ")}
                        </Badge>
                      </td>
                      <td className="py-3 text-right">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setSelectedInvoiceId(inv.invoice_id)}
                        >
                          View
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Detailed Invoice Modal */}
      {selectedInvoiceId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="max-h-[85vh] w-full max-w-2xl overflow-auto shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="text-base">
                  Invoice {detailQuery.data?.invoice_number || "Details"}
                </CardTitle>
                <CardDescription>
                  {detailQuery.data?.chain_code} • {detailQuery.data?.buyer_name || "Unknown buyer"}
                </CardDescription>
              </div>
              <Button variant="ghost" size="icon" onClick={() => setSelectedInvoiceId(null)}>
                <X className="h-4 w-4" />
              </Button>
            </CardHeader>
            <CardContent className="space-y-4">
              {detailQuery.isLoading ? (
                <div className="flex items-center justify-center py-8 text-xs text-slate-500">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
                  Loading payment history...
                </div>
              ) : detailQuery.data ? (
                <>
                  <div className="rounded-md border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                    {detailQuery.data.explanation}
                  </div>

                  {detailQuery.data.reconciliation_warnings.length > 0 && (
                    <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 space-y-1">
                      <div className="font-semibold">Reconciliation Warnings</div>
                      {detailQuery.data.reconciliation_warnings.map((w, idx) => (
                        <div key={idx}>• {w}</div>
                      ))}
                    </div>
                  )}

                  <div className="space-y-2">
                    <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Linked Payment Records ({detailQuery.data.payments.length})
                    </h4>
                    {detailQuery.data.payments.length === 0 ? (
                      <p className="text-xs text-slate-500">
                        No payment records uploaded for this invoice.
                      </p>
                    ) : (
                      <div className="space-y-2">
                        {detailQuery.data.payments.map((p) => (
                          <div
                            key={p.document_id}
                            className="flex items-center justify-between rounded border border-slate-200 p-3 text-xs"
                          >
                            <div>
                              <div className="font-medium text-navy-900">
                                {p.payment_reference || p.document_id.slice(0, 8)}
                              </div>
                              <div className="text-slate-500">
                                {p.payment_date ? formatDate(p.payment_date) : "No date"} •{" "}
                                {p.verification_status}
                              </div>
                              {p.exclusion_reason && (
                                <div className="mt-0.5 text-[11px] text-amber-700">
                                  {p.exclusion_reason}
                                </div>
                              )}
                            </div>
                            <div className="text-right">
                              <div className="font-semibold text-navy-900">
                                {formatCurrency(p.amount_paid, p.currency)}
                              </div>
                              <Badge variant={p.included_in_total ? "success" : "warning"}>
                                {p.included_in_total ? "Counted" : "Excluded"}
                              </Badge>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </>
              ) : null}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
