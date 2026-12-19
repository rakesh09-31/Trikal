import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  Play,
  Scale,
} from "lucide-react";
import {
  apiClient,
  type DiscrepancyItem,
  type DiscrepancyReviewStatus,
} from "@/lib/api";
import { formatCurrency } from "@/lib/format";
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

type FilterMode = "all" | "unresolved" | "resolved" | "critical" | "missing_evidence";

export function ReconciliationPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const [selectedChainId, setSelectedChainId] = useState(searchParams.get("chainId") ?? "");
  const [filterMode, setFilterMode] = useState<FilterMode>("all");
  const [editingDisc, setEditingDisc] = useState<DiscrepancyItem | null>(null);
  const [reviewStatus, setReviewStatus] = useState<DiscrepancyReviewStatus>("reviewed");
  const [reviewNote, setReviewNote] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const chainsQuery = useQuery({
    queryKey: ["chains-options", orgId],
    queryFn: () =>
      apiClient.listChains(token, { include_archived: false, page: 1, page_size: 100 }, orgId),
    enabled: Boolean(token && orgId),
  });

  const recQuery = useQuery({
    queryKey: ["reconciliation", orgId, selectedChainId],
    queryFn: () => apiClient.getReconciliation(token, selectedChainId, orgId),
    enabled: Boolean(token && orgId && selectedChainId),
    retry: false,
  });

  const reconcileMutation = useMutation({
    mutationFn: () => apiClient.reconcileChain(token, selectedChainId, orgId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reconciliation", orgId, selectedChainId] });
      setBanner({ type: "success", text: "Deterministic reconciliation completed." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const updateDiscMutation = useMutation({
    mutationFn: () =>
      apiClient.updateDiscrepancy(
        token,
        editingDisc!.id,
        { review_status: reviewStatus, note: reviewNote.trim() },
        orgId
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reconciliation", orgId, selectedChainId] });
      setEditingDisc(null);
      setReviewNote("");
      setBanner({ type: "success", text: "Discrepancy review saved to audit trail." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  function handleSelectChain(id: string) {
    setSelectedChainId(id);
    setBanner(null);
    if (id) setSearchParams({ chainId: id });
    else setSearchParams({});
  }

  const chains = chainsQuery.data?.items ?? [];
  const rec = recQuery.data;

  const filteredDiscrepancies = (rec?.discrepancies ?? []).filter((d) => {
    if (filterMode === "unresolved") return !d.resolved;
    if (filterMode === "resolved") return d.resolved;
    if (filterMode === "critical") return d.severity === "critical";
    if (filterMode === "missing_evidence") return d.comparison_type === "missing_evidence";
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Reconciliation</h2>
          <p className="text-sm text-slate-500">
            Deterministic 5-way checks across PO, Delivery Challan, Acceptance, Invoice, and Payment.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedChainId}
            onChange={(e) => handleSelectChain(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-navy-900"
          >
            <option value="">Select transaction...</option>
            {chains.map((c) => (
              <option key={c.id} value={c.id}>
                {c.chain_code} — {c.title}
              </option>
            ))}
          </select>

          {selectedChainId && (
            <Button
              size="sm"
              onClick={() => reconcileMutation.mutate()}
              disabled={reconcileMutation.isPending}
            >
              {reconcileMutation.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4" />
              )}
              Run Reconciliation
            </Button>
          )}
        </div>
      </div>

      {banner && (
        <div
          className={`flex items-center gap-2 rounded-md border p-3 text-xs ${
            banner.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-red-200 bg-red-50 text-red-800"
          }`}
        >
          {banner.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          ) : (
            <AlertCircle className="h-4 w-4 text-red-600" />
          )}
          <span>{banner.text}</span>
        </div>
      )}

      {!selectedChainId ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-slate-500">
            Select a transaction above to view or run deterministic reconciliation.
          </CardContent>
        </Card>
      ) : recQuery.isLoading ? (
        <div className="flex items-center justify-center py-16 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading reconciliation results...
        </div>
      ) : recQuery.error && !rec ? (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <Scale className="mx-auto h-8 w-8 text-slate-400" />
            <p className="text-sm text-slate-600">
              No reconciliation results yet for this transaction.
            </p>
            <Button size="sm" onClick={() => reconcileMutation.mutate()}>
              Run Reconciliation
            </Button>
          </CardContent>
        </Card>
      ) : rec ? (
        <>
          {/* Overall Health & Financial Summary */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="text-xs">Transaction Health</CardDescription>
                <div className="pt-1">
                  <Badge
                    variant={
                      rec.overall_status === "verified"
                        ? "success"
                        : rec.overall_status === "disputed"
                          ? "critical"
                          : "warning"
                    }
                    className="uppercase"
                  >
                    {rec.overall_status.replace("_", " ")}
                  </Badge>
                </div>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="text-xs">Invoice Total</CardDescription>
                <CardTitle className="text-xl font-bold text-navy-900">
                  {formatCurrency(rec.financial_summary.invoice_total)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="text-xs">Verified Payments</CardDescription>
                <CardTitle className="text-xl font-bold text-emerald-700">
                  {formatCurrency(rec.financial_summary.verified_payments ?? 0)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="text-xs">Outstanding Balance</CardDescription>
                <CardTitle className="text-xl font-bold text-amber-700">
                  {formatCurrency(rec.financial_summary.outstanding_balance)}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          {/* 4 Comparison Panels */}
          <div className="grid gap-4 md:grid-cols-2">
            {rec.comparisons.map((panel) => (
              <Card
                key={panel.key}
                className={
                  panel.status === "matched"
                    ? "border-emerald-200"
                    : panel.status === "discrepancy"
                      ? "border-red-200"
                      : "border-amber-200"
                }
              >
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-sm">{panel.title}</CardTitle>
                    <Badge
                      variant={
                        panel.status === "matched"
                          ? "success"
                          : panel.status === "discrepancy"
                            ? "critical"
                            : "warning"
                      }
                    >
                      {panel.status.replace("_", " ")}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-2 text-xs">
                  <div className="grid grid-cols-3 gap-2 rounded bg-slate-50 p-2.5">
                    <div>
                      <div className="text-[10px] text-slate-500">{panel.source_label}</div>
                      <div className="font-semibold text-navy-900">{panel.expected_value ?? "—"}</div>
                    </div>
                    <div>
                      <div className="text-[10px] text-slate-500">{panel.target_label}</div>
                      <div className="font-semibold text-navy-900">{panel.actual_value ?? "—"}</div>
                    </div>
                    <div>
                      <div className="text-[10px] text-slate-500">Difference</div>
                      <div className="font-semibold text-navy-900">{panel.difference ?? "—"}</div>
                    </div>
                  </div>
                  <p className="text-slate-600">{panel.summary}</p>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Discrepancy Log & Filters */}
          <Card>
            <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle className="text-sm">Discrepancies ({filteredDiscrepancies.length})</CardTitle>
                <CardDescription>Review and resolve findings with an audit explanation.</CardDescription>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(
                  [
                    ["all", "All"],
                    ["unresolved", "Unresolved"],
                    ["resolved", "Resolved"],
                    ["critical", "Critical"],
                    ["missing_evidence", "Missing Evidence"],
                  ] as [FilterMode, string][]
                ).map(([mode, label]) => (
                  <Button
                    key={mode}
                    size="sm"
                    variant={filterMode === mode ? "secondary" : "outline"}
                    onClick={() => setFilterMode(mode)}
                  >
                    {label}
                  </Button>
                ))}
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {filteredDiscrepancies.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500">
                  No discrepancies match this filter.
                </div>
              ) : (
                filteredDiscrepancies.map((d) => (
                  <div
                    key={d.id}
                    className="flex flex-col gap-2 rounded-md border border-slate-200 bg-slate-50/70 p-3.5 text-xs sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge
                          variant={
                            d.severity === "critical"
                              ? "critical"
                              : d.severity === "high" || d.severity === "medium"
                                ? "warning"
                                : "default"
                          }
                        >
                          {d.severity}
                        </Badge>
                        <span className="font-mono text-[11px] font-semibold text-navy-900">
                          {d.rule_code}
                        </span>
                        <Badge variant={d.resolved ? "success" : "default"}>
                          {d.review_status}
                        </Badge>
                      </div>
                      <p className="text-slate-700">{d.message}</p>
                      {d.resolution_note && (
                        <p className="text-[11px] text-emerald-700">Note: {d.resolution_note}</p>
                      )}
                    </div>

                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setEditingDisc(d);
                        setReviewStatus(d.resolved ? "resolved" : "reviewed");
                        setReviewNote(d.resolution_note ?? "");
                      }}
                    >
                      Review
                    </Button>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </>
      ) : null}

      {editingDisc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-md shadow-xl">
            <CardHeader>
              <CardTitle className="text-sm">Review Discrepancy</CardTitle>
              <CardDescription>{editingDisc.rule_code}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-xs text-slate-600">{editingDisc.message}</p>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Status</label>
                <select
                  value={reviewStatus}
                  onChange={(e) => setReviewStatus(e.target.value as DiscrepancyReviewStatus)}
                  className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs"
                >
                  <option value="reviewed">Reviewed</option>
                  <option value="resolved">Resolved</option>
                  <option value="open">Re-open</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Explanation / Audit Note *
                </label>
                <textarea
                  rows={3}
                  value={reviewNote}
                  onChange={(e) => setReviewNote(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="outline" size="sm" onClick={() => setEditingDisc(null)}>
                  Cancel
                </Button>
                <Button
                  size="sm"
                  disabled={updateDiscMutation.isPending || reviewNote.trim().length < 2}
                  onClick={() => updateDiscMutation.mutate()}
                >
                  Save Review
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
