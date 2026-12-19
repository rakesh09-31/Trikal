import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Clock,
  FileEdit,
  Send,
  ShoppingCart,
  Store,
  X,
  XCircle,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, type PurchaseOrder, type SalesOrder } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

function statusVariant(status: string): "success" | "warning" | "critical" | "default" {
  if (["accepted", "confirmed", "completed", "goods_received"].includes(status)) return "success";
  if (["awaiting_supplier_confirmation", "issued", "amendment_requested"].includes(status)) return "warning";
  if (["rejected", "cancelled", "disputed"].includes(status)) return "critical";
  return "default";
}

function formatMoney(amount: number | undefined, currency = "INR") {
  const value = Number(amount ?? 0);
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency }).format(value);
  } catch {
    return `${currency} ${value.toFixed(2)}`;
  }
}

export function OrdersPage() {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [tab, setTab] = useState<"po" | "so">("po");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [selectedPoId, setSelectedPoId] = useState<string | null>(null);
  const [amendOrderId, setAmendOrderId] = useState<string | null>(null);
  const [amendReason, setAmendReason] = useState("");
  const [amendDeliveryDate, setAmendDeliveryDate] = useState("");
  const [amendPaymentTerms, setAmendPaymentTerms] = useState("");

  const [rejectTarget, setRejectTarget] = useState<{ kind: "po" | "so"; id: string; label: string } | null>(null);
  const [rejectReason, setRejectReason] = useState("");

  const posQuery = useQuery({
    queryKey: ["purchase-orders", orgId],
    queryFn: () => apiClient.listPurchaseOrders(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const sosQuery = useQuery({
    queryKey: ["sales-orders", orgId],
    queryFn: () => apiClient.listSalesOrders(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const timelineQuery = useQuery({
    queryKey: ["order-timeline", selectedPoId, orgId],
    queryFn: () => apiClient.getOrderTimeline(token, selectedPoId!, orgId),
    enabled: Boolean(token && orgId && selectedPoId),
  });

  const amendmentsQuery = useQuery({
    queryKey: ["order-amendments", selectedPoId, orgId],
    queryFn: () => apiClient.listAmendments(token, selectedPoId!, orgId),
    enabled: Boolean(token && orgId && selectedPoId),
  });

  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["purchase-orders"] });
    void queryClient.invalidateQueries({ queryKey: ["sales-orders"] });
    void queryClient.invalidateQueries({ queryKey: ["order-timeline"] });
    void queryClient.invalidateQueries({ queryKey: ["order-amendments"] });
  };

  const issueMut = useMutation({
    mutationFn: (id: string) => apiClient.issuePo(token, id, orgId),
    onSuccess: (po) => {
      setFeedback({ type: "ok", msg: `Issued ${po.po_number}. Supplier Sales Order created.` });
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", msg: err.message }),
  });

  const cancelMut = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => apiClient.cancelPo(token, id, reason, orgId),
    onSuccess: (po) => {
      setFeedback({ type: "ok", msg: `Cancelled ${po.po_number}.` });
      setRejectTarget(null);
      setRejectReason("");
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", msg: err.message }),
  });

  const acceptMut = useMutation({
    mutationFn: (id: string) => apiClient.acceptSo(token, id, {}, orgId),
    onSuccess: (so) => {
      setFeedback({ type: "ok", msg: `Accepted Sales Order ${so.so_number}.` });
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", msg: err.message }),
  });

  const rejectSoMut = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => apiClient.rejectSo(token, id, reason, orgId),
    onSuccess: (so) => {
      setFeedback({ type: "ok", msg: `Rejected Sales Order ${so.so_number}.` });
      setRejectTarget(null);
      setRejectReason("");
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", msg: err.message }),
  });

  const amendMut = useMutation({
    mutationFn: () => {
      const changes: Record<string, unknown> = {};
      if (amendDeliveryDate.trim()) changes.delivery_date = amendDeliveryDate.trim();
      if (amendPaymentTerms.trim()) changes.payment_terms = amendPaymentTerms.trim();
      return apiClient.requestAmendment(
        token,
        amendOrderId!,
        { reason: amendReason.trim(), proposed_changes: changes },
        orgId
      );
    },
    onSuccess: () => {
      setFeedback({ type: "ok", msg: "Amendment request submitted for counterparty approval." });
      setAmendOrderId(null);
      setAmendReason("");
      setAmendDeliveryDate("");
      setAmendPaymentTerms("");
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", msg: err.message }),
  });

  const decideAmendMut = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      approve ? apiClient.approveAmendment(token, id, undefined, orgId) : apiClient.rejectAmendment(token, id, undefined, orgId),
    onSuccess: (_, vars) => {
      setFeedback({ type: "ok", msg: `Amendment ${vars.approve ? "approved" : "rejected"}.` });
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", msg: err.message }),
  });

  const pos = posQuery.data ?? [];
  const sos = sosQuery.data ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Purchase &amp; Sales Orders</h1>
          <p className="text-sm text-slate-500">
            Synchronized buyer Purchase Orders and supplier Sales Orders with formal amendments and immutable audit timelines.
          </p>
        </div>
        <div className="flex gap-2 rounded-xl border border-slate-200 bg-white p-1">
          <button
            type="button"
            onClick={() => setTab("po")}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
              tab === "po" ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <ShoppingCart className="h-4 w-4" /> Purchase Orders ({pos.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("so")}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
              tab === "so" ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <Store className="h-4 w-4" /> Sales Orders ({sos.length})
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`flex items-center justify-between rounded-xl border px-4 py-3 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-red-200 bg-red-50 text-red-700"
          }`}
        >
          <span>{feedback.msg}</span>
          <button type="button" onClick={() => setFeedback(null)} className="ml-4 opacity-70 hover:opacity-100">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {tab === "po" && (
        <div className="space-y-3">
          {posQuery.isLoading ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">Loading purchase orders...</CardContent></Card>
          ) : posQuery.isError ? (
            <Card><CardContent className="p-6 text-sm text-red-600">{(posQuery.error as Error).message}</CardContent></Card>
          ) : pos.length === 0 ? (
            <Card>
              <CardContent className="p-10 text-center text-sm text-slate-500">
                No Purchase Orders yet. Award a quotation in RFQs &amp; Quotes to generate a Purchase Order.
              </CardContent>
            </Card>
          ) : (
            pos.map((po: PurchaseOrder) => (
              <Card key={po.id} className="overflow-hidden border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-4 p-5">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{po.po_number}</span>
                      <Badge variant={statusVariant(po.status)} className="capitalize">
                        {po.status.replace(/_/g, " ")}
                      </Badge>
                      <span className="text-xs text-slate-400">v{po.version_number}</span>
                    </div>
                    <p className="text-sm text-slate-600">
                      Supplier: <span className="font-medium text-navy-900">{po.supplier_name || "Supplier"}</span>
                      {po.payment_terms ? ` · ${po.payment_terms}` : ""}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="mr-2 text-base font-bold text-navy-900">
                      {formatMoney(po.total_amount, po.currency)}
                    </span>
                    {po.status === "draft" && (
                      <Button size="sm" onClick={() => issueMut.mutate(po.id)} disabled={issueMut.isPending}>
                        <Send className="h-3.5 w-3.5" /> Issue PO
                      </Button>
                    )}
                    {!["completed", "cancelled", "delivered", "goods_received"].includes(po.status) && (
                      <>
                        <Button size="sm" variant="outline" onClick={() => setAmendOrderId(po.id)}>
                          <FileEdit className="h-3.5 w-3.5" /> Amend
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="text-red-600 hover:bg-red-50"
                          onClick={() => setRejectTarget({ kind: "po", id: po.id, label: po.po_number })}
                        >
                          <XCircle className="h-3.5 w-3.5" /> Cancel
                        </Button>
                      </>
                    )}
                    <Button size="sm" variant="ghost" onClick={() => setSelectedPoId(po.id)}>
                      <Clock className="h-3.5 w-3.5" /> Timeline
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "so" && (
        <div className="space-y-3">
          {sosQuery.isLoading ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">Loading sales orders...</CardContent></Card>
          ) : sosQuery.isError ? (
            <Card><CardContent className="p-6 text-sm text-red-600">{(sosQuery.error as Error).message}</CardContent></Card>
          ) : sos.length === 0 ? (
            <Card>
              <CardContent className="p-10 text-center text-sm text-slate-500">
                No incoming Sales Orders yet. Issued buyer Purchase Orders will appear here.
              </CardContent>
            </Card>
          ) : (
            sos.map((so: SalesOrder) => (
              <Card key={so.id} className="overflow-hidden border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-4 p-5">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{so.so_number}</span>
                      <span className="text-xs text-slate-400">({so.po_number})</span>
                      <Badge variant={statusVariant(so.status)} className="capitalize">
                        {so.status.replace(/_/g, " ")}
                      </Badge>
                    </div>
                    <p className="text-sm text-slate-600">
                      Buyer: <span className="font-medium text-navy-900">{so.buyer_name || "Buyer"}</span>
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="mr-2 text-base font-bold text-navy-900">
                      {formatMoney(so.total_amount, so.currency)}
                    </span>
                    {["awaiting_supplier_confirmation", "issued"].includes(so.status) && (
                      <>
                        <Button size="sm" onClick={() => acceptMut.mutate(so.id)} disabled={acceptMut.isPending}>
                          <CheckCircle2 className="h-3.5 w-3.5" /> Accept
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="text-red-600 hover:bg-red-50"
                          onClick={() => setRejectTarget({ kind: "so", id: so.id, label: so.so_number })}
                        >
                          <XCircle className="h-3.5 w-3.5" /> Reject
                        </Button>
                      </>
                    )}
                    <Button size="sm" variant="outline" onClick={() => setAmendOrderId(so.purchase_order_id)}>
                      <FileEdit className="h-3.5 w-3.5" /> Amend
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setSelectedPoId(so.purchase_order_id)}>
                      <Clock className="h-3.5 w-3.5" /> Timeline
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {/* Cancel / Reject Reason Modal */}
      {rejectTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-navy-900">
              {rejectTarget.kind === "po" ? "Cancel" : "Reject"} {rejectTarget.label}
            </h2>
            <p className="mt-1 text-xs text-slate-500">Provide a clear reason for this immutable order action.</p>
            <textarea
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              rows={3}
              placeholder="Reason..."
              className="mt-3 w-full rounded-xl border border-slate-200 p-3 text-sm focus:border-navy-900 focus:outline-none"
            />
            <div className="mt-4 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setRejectTarget(null)}>Close</Button>
              <Button
                disabled={rejectReason.trim().length < 3 || cancelMut.isPending || rejectSoMut.isPending}
                onClick={() =>
                  rejectTarget.kind === "po"
                    ? cancelMut.mutate({ id: rejectTarget.id, reason: rejectReason.trim() })
                    : rejectSoMut.mutate({ id: rejectTarget.id, reason: rejectReason.trim() })
                }
              >
                Confirm {rejectTarget.kind === "po" ? "Cancellation" : "Rejection"}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Request Amendment Modal */}
      {amendOrderId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-navy-900">Request Order Amendment</h2>
            <p className="mt-1 text-xs text-slate-500">
              Material changes require approval from the counterparty before updating active order terms.
            </p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-600">Reason *</label>
                <textarea
                  value={amendReason}
                  onChange={(e) => setAmendReason(e.target.value)}
                  rows={2}
                  className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm"
                  placeholder="Describe the requested change..."
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Proposed Delivery Date (optional)</label>
                <input
                  type="date"
                  value={amendDeliveryDate}
                  onChange={(e) => setAmendDeliveryDate(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Proposed Payment Terms (optional)</label>
                <input
                  type="text"
                  value={amendPaymentTerms}
                  onChange={(e) => setAmendPaymentTerms(e.target.value)}
                  placeholder="e.g. Net 30"
                  className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm"
                />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setAmendOrderId(null)}>Close</Button>
              <Button disabled={amendReason.trim().length < 3 || amendMut.isPending} onClick={() => amendMut.mutate()}>
                Submit Amendment
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Timeline & Amendments Modal */}
      {selectedPoId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="max-h-[85vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-navy-900">Order Timeline &amp; Amendments</h2>
              <button type="button" onClick={() => setSelectedPoId(null)} className="rounded-md p-1 text-slate-400 hover:bg-slate-100">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">Amendments</h3>
              {amendmentsQuery.isLoading ? (
                <p className="text-xs text-slate-500">Loading amendments...</p>
              ) : (amendmentsQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-slate-500">No amendments requested.</p>
              ) : (
                (amendmentsQuery.data ?? []).map((a) => (
                  <div key={a.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-navy-900">v{a.version_number} — {a.reason}</span>
                      <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
                    </div>
                    {a.status === "pending" && a.approving_org_id === orgId && (
                      <div className="mt-2 flex gap-2">
                        <Button size="sm" onClick={() => decideAmendMut.mutate({ id: a.id, approve: true })}>Approve</Button>
                        <Button size="sm" variant="outline" onClick={() => decideAmendMut.mutate({ id: a.id, approve: false })}>Reject</Button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>

            <div className="mt-5 space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">Immutable Event Log</h3>
              {timelineQuery.isLoading ? (
                <p className="text-xs text-slate-500">Loading events...</p>
              ) : (timelineQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-slate-500">No events recorded yet.</p>
              ) : (
                <div className="space-y-2">
                  {(timelineQuery.data ?? []).map((ev) => (
                    <div key={ev.id} className="rounded-xl bg-[#F7F8FA] p-3 text-xs">
                      <div className="flex items-center justify-between font-semibold text-navy-900">
                        <span>{ev.action}</span>
                        <span className="font-normal text-slate-400">
                          {ev.created_at ? new Date(ev.created_at).toLocaleString() : ""}
                        </span>
                      </div>
                      {(ev.previous_status || ev.new_status) && (
                        <p className="mt-0.5 text-slate-500">
                          {ev.previous_status ?? "—"} → {ev.new_status ?? "—"}
                        </p>
                      )}
                      {ev.note && <p className="mt-1 text-slate-600">{ev.note}</p>}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
