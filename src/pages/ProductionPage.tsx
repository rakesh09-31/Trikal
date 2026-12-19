import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  ClipboardPlus,
  Factory,
  Layers,
  PackageCheck,
  PauseCircle,
  Play,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, type ProductionOrder } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

function statusVariant(status: string): "success" | "warning" | "critical" | "default" {
  if (["completed", "approved", "passed", "received"].includes(status)) return "success";
  if (["in_progress", "scheduled", "submitted", "quality_inspection", "inspection_requested"].includes(status))
    return "warning";
  if (["on_hold", "rejected", "cancelled", "failed"].includes(status)) return "critical";
  return "default";
}

export function ProductionPage() {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [tab, setTab] = useState<"orders" | "boms" | "batches" | "procurement">("orders");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [showNewOrder, setShowNewOrder] = useState(false);
  const [newProductId, setNewProductId] = useState("");
  const [newQty, setNewQty] = useState("100");
  const [newDue, setNewDue] = useState("");

  const [showNewProc, setShowNewProc] = useState(false);
  const [procDept, setProcDept] = useState("Production");
  const [procDesc, setProcDesc] = useState("");
  const [procQty, setProcQty] = useState("50");

  const summaryQ = useQuery({
    queryKey: ["production-summary", orgId],
    queryFn: () => apiClient.getProductionSummary(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const ordersQ = useQuery({
    queryKey: ["production-orders", orgId],
    queryFn: () => apiClient.listProductionOrders(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const bomsQ = useQuery({
    queryKey: ["production-boms", orgId],
    queryFn: () => apiClient.listBoms(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const batchesQ = useQuery({
    queryKey: ["production-batches", orgId],
    queryFn: () => apiClient.listProductionBatches(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const procQ = useQuery({
    queryKey: ["procurement-requests", orgId],
    queryFn: () => apiClient.listProcurementRequests(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const productsQ = useQuery({
    queryKey: ["products-mine", orgId],
    queryFn: () => apiClient.listProducts(token, { mine_only: true }, orgId),
    enabled: Boolean(token && orgId),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["production-summary"] });
    void queryClient.invalidateQueries({ queryKey: ["production-orders"] });
    void queryClient.invalidateQueries({ queryKey: ["production-boms"] });
    void queryClient.invalidateQueries({ queryKey: ["production-batches"] });
    void queryClient.invalidateQueries({ queryKey: ["procurement-requests"] });
  };

  const createOrderMut = useMutation({
    mutationFn: () =>
      apiClient.createProductionOrder(
        token,
        {
          product_id: newProductId,
          required_quantity: Number(newQty),
          expected_completion_date: newDue || undefined,
        },
        orgId
      ),
    onSuccess: (o) => {
      setFeedback({ type: "ok", msg: `Created production order ${o.production_number}.` });
      setShowNewOrder(false);
      setNewProductId("");
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const startMut = useMutation({
    mutationFn: (id: string) => apiClient.startProductionOrder(token, id, orgId),
    onSuccess: (o) => {
      setFeedback({ type: "ok", msg: `Started ${o.production_number}.` });
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const holdMut = useMutation({
    mutationFn: (id: string) => apiClient.holdProductionOrder(token, id, "Operational hold", orgId),
    onSuccess: (o) => {
      setFeedback({ type: "ok", msg: `Placed ${o.production_number} on hold.` });
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const completeMut = useMutation({
    mutationFn: (id: string) => apiClient.completeProductionOrder(token, id, {}, orgId),
    onSuccess: (o) => {
      setFeedback({ type: "ok", msg: `Completed ${o.production_number}.` });
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const createProcMut = useMutation({
    mutationFn: () =>
      apiClient.createProcurementRequest(
        token,
        {
          request_type: "raw_material",
          department: procDept,
          items: [{ description: procDesc.trim(), quantity: Number(procQty), unit: "pcs" }],
        },
        orgId
      ),
    onSuccess: (r) => {
      setFeedback({ type: "ok", msg: `Created procurement request ${r.request_reference}.` });
      setShowNewProc(false);
      setProcDesc("");
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const submitProcMut = useMutation({
    mutationFn: (id: string) => apiClient.submitProcurementRequest(token, id, orgId),
    onSuccess: () => {
      setFeedback({ type: "ok", msg: "Procurement request submitted for approval." });
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const approveProcMut = useMutation({
    mutationFn: (id: string) => apiClient.approveProcurementRequest(token, id, orgId),
    onSuccess: () => {
      setFeedback({ type: "ok", msg: "Procurement request approved." });
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const s = summaryQ.data;
  const kpis = [
    { label: "Total Orders", value: s?.total_orders ?? 0 },
    { label: "Planned", value: s?.planned_orders ?? 0 },
    { label: "Active", value: s?.active_orders ?? 0 },
    { label: "Delayed", value: s?.delayed_orders ?? 0 },
    { label: "Completed", value: s?.completed_orders ?? 0 },
    { label: "Material Shortages", value: s?.material_shortages ?? 0 },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Production &amp; Operations</h1>
          <p className="text-sm text-slate-500">
            Manage manufacturing orders, Bills of Materials, batches, MRP shortages, and internal procurement requests.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => setShowNewProc(true)}>
            <ClipboardPlus className="h-4 w-4" /> New Procurement Request
          </Button>
          <Button size="sm" onClick={() => setShowNewOrder(true)}>
            <Factory className="h-4 w-4" /> New Production Order
          </Button>
        </div>
      </div>

      {/* Live KPI row */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {kpis.map((k) => (
          <Card key={k.label} className="border-slate-200">
            <CardContent className="p-4">
              <div className="text-xs font-medium text-slate-500">{k.label}</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">{summaryQ.isLoading ? "—" : k.value}</div>
            </CardContent>
          </Card>
        ))}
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
          <button type="button" onClick={() => setFeedback(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-1 w-fit">
        {[
          { id: "orders", label: `Production Orders (${(ordersQ.data ?? []).length})`, icon: Factory },
          { id: "boms", label: `BOMs (${(bomsQ.data ?? []).length})`, icon: Layers },
          { id: "batches", label: `Batches (${(batchesQ.data ?? []).length})`, icon: PackageCheck },
          { id: "procurement", label: `Procurement (${(procQ.data ?? []).length})`, icon: ClipboardPlus },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as typeof tab)}
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                tab === t.id ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" /> {t.label}
            </button>
          );
        })}
      </div>

      {tab === "orders" && (
        <div className="space-y-3">
          {(ordersQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No production orders yet.</CardContent></Card>
          ) : (
            (ordersQ.data ?? []).map((o: ProductionOrder) => (
              <Card key={o.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{o.production_number}</span>
                      <Badge variant={statusVariant(o.status)} className="capitalize">{o.status.replace(/_/g, " ")}</Badge>
                      <Badge variant="default" className="uppercase text-[10px]">{o.priority}</Badge>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">
                      {o.product_name || "Product"} · Qty: <span className="font-semibold text-navy-900">{o.required_quantity}</span>
                      {o.expected_completion_date ? ` · Due: ${o.expected_completion_date}` : ""}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {["planned", "scheduled", "ready", "on_hold"].includes(o.status) && (
                      <Button size="sm" onClick={() => startMut.mutate(o.id)}>
                        <Play className="h-3.5 w-3.5" /> Start
                      </Button>
                    )}
                    {["in_progress", "quality_inspection"].includes(o.status) && (
                      <>
                        <Button size="sm" onClick={() => completeMut.mutate(o.id)}>
                          <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => holdMut.mutate(o.id)}>
                          <PauseCircle className="h-3.5 w-3.5" /> Hold
                        </Button>
                      </>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "boms" && (
        <div className="space-y-3">
          {(bomsQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No Bills of Materials defined yet.</CardContent></Card>
          ) : (
            (bomsQ.data ?? []).map((b) => (
              <Card key={b.id} className="border-slate-200">
                <CardContent className="flex items-center justify-between p-5">
                  <div>
                    <div className="font-mono text-sm font-bold text-navy-900">{b.bom_code} — {b.name}</div>
                    <p className="text-xs text-slate-500">{b.product_name} · {b.version_count} version(s)</p>
                  </div>
                  <Badge variant={statusVariant(b.status)}>{b.status}</Badge>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "batches" && (
        <div className="space-y-3">
          {(batchesQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No production batches recorded yet.</CardContent></Card>
          ) : (
            (batchesQ.data ?? []).map((b) => (
              <Card key={b.id} className="border-slate-200">
                <CardContent className="flex items-center justify-between p-5">
                  <div>
                    <div className="font-mono text-sm font-bold text-navy-900">{b.batch_number}</div>
                    <p className="text-xs text-slate-500">{b.product_name} · Planned: {b.planned_quantity} · Actual: {b.actual_quantity}</p>
                  </div>
                  <div className="flex gap-2">
                    <Badge variant={statusVariant(b.status)}>{b.status}</Badge>
                    <Badge variant={statusVariant(b.quality_status)}>QC: {b.quality_status.replace(/_/g, " ")}</Badge>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "procurement" && (
        <div className="space-y-3">
          {(procQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No internal procurement requests yet.</CardContent></Card>
          ) : (
            (procQ.data ?? []).map((p) => (
              <Card key={p.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{p.request_reference}</span>
                      <Badge variant={statusVariant(p.status)} className="capitalize">{p.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="text-xs text-slate-500">{p.request_type.replace(/_/g, " ")} · {p.department || "General"}</p>
                  </div>
                  <div className="flex gap-2">
                    {p.status === "draft" && (
                      <Button size="sm" onClick={() => submitProcMut.mutate(p.id)}>Submit</Button>
                    )}
                    {["submitted", "under_review"].includes(p.status) && (
                      <Button size="sm" onClick={() => approveProcMut.mutate(p.id)}>Approve</Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {/* New Production Order Modal */}
      {showNewOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-navy-900">New Production Order</h2>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-600">Product *</label>
                <select
                  value={newProductId}
                  onChange={(e) => setNewProductId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm"
                >
                  <option value="">Select product...</option>
                  {(productsQ.data ?? []).map((p) => (
                    <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Required Quantity *</label>
                <input type="number" min="1" value={newQty} onChange={(e) => setNewQty(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Expected Completion Date</label>
                <input type="date" value={newDue} onChange={(e) => setNewDue(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowNewOrder(false)}>Cancel</Button>
              <Button disabled={!newProductId || Number(newQty) <= 0 || createOrderMut.isPending} onClick={() => createOrderMut.mutate()}>Create Order</Button>
            </div>
          </div>
        </div>
      )}

      {/* New Procurement Request Modal */}
      {showNewProc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-navy-900">New Procurement Request</h2>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-600">Department</label>
                <input value={procDept} onChange={(e) => setProcDept(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Material / Item Description *</label>
                <input value={procDesc} onChange={(e) => setProcDesc(e.target.value)} placeholder="e.g. Steel Rod 12mm" className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Quantity *</label>
                <input type="number" min="1" value={procQty} onChange={(e) => setProcQty(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowNewProc(false)}>Cancel</Button>
              <Button disabled={!procDesc.trim() || Number(procQty) <= 0 || createProcMut.isPending} onClick={() => createProcMut.mutate()}>Create Request</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
