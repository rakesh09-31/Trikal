import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, MapPin, PackageCheck, Send, Truck, X, XCircle } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, type DispatchRecord, type GoodsReceiptRecord, type ShipmentRecord } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

function statusVariant(status: string): "success" | "warning" | "critical" | "default" {
  if (["delivered", "fully_received", "assigned"].includes(status)) return "success";
  if (["packed", "dispatched", "in_transit", "partially_delivered", "assignment_pending", "received_with_discrepancies"].includes(status))
    return "warning";
  if (["delivery_failed", "cancelled", "rejected", "delayed"].includes(status)) return "critical";
  return "default";
}

export function LogisticsPage() {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [tab, setTab] = useState<"dispatches" | "shipments" | "receipts">("shipments");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [trackId, setTrackId] = useState<string | null>(null);

  const dispatchesQ = useQuery({
    queryKey: ["dispatches", orgId],
    queryFn: () => apiClient.listDispatches(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const shipmentsQ = useQuery({
    queryKey: ["shipments", orgId],
    queryFn: () => apiClient.listShipments(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const receiptsQ = useQuery({
    queryKey: ["goods-receipts", orgId],
    queryFn: () => apiClient.listGoodsReceipts(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const trackingQ = useQuery({
    queryKey: ["shipment-tracking", trackId, orgId],
    queryFn: () => apiClient.getShipmentTracking(token, trackId!, orgId),
    enabled: Boolean(token && orgId && trackId),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["dispatches"] });
    void queryClient.invalidateQueries({ queryKey: ["shipments"] });
    void queryClient.invalidateQueries({ queryKey: ["goods-receipts"] });
    void queryClient.invalidateQueries({ queryKey: ["shipment-tracking"] });
  };

  const packMut = useMutation({
    mutationFn: (id: string) => apiClient.packDispatch(token, id, orgId),
    onSuccess: (d) => { setFeedback({ type: "ok", msg: `Packed ${d.dispatch_reference}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });
  const sendMut = useMutation({
    mutationFn: (id: string) => apiClient.sendDispatch(token, id, orgId),
    onSuccess: (d) => { setFeedback({ type: "ok", msg: `Dispatched ${d.dispatch_reference}. Order status updated.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });
  const acceptMut = useMutation({
    mutationFn: (id: string) => apiClient.acceptShipment(token, id, orgId),
    onSuccess: (s) => { setFeedback({ type: "ok", msg: `Accepted assignment for ${s.shipment_reference}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });
  const confirmGrMut = useMutation({
    mutationFn: (id: string) => apiClient.confirmGoodsReceipt(token, id, orgId),
    onSuccess: (g) => { setFeedback({ type: "ok", msg: `Confirmed goods receipt ${g.receipt_reference}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });
  const rejectGrMut = useMutation({
    mutationFn: (id: string) => apiClient.rejectGoodsReceipt(token, id, orgId),
    onSuccess: (g) => { setFeedback({ type: "ok", msg: `Rejected goods receipt ${g.receipt_reference}. No stock added.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const dispatches = dispatchesQ.data ?? [];
  const shipments = shipmentsQ.data ?? [];
  const receipts = receiptsQ.data ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Dispatch, Logistics &amp; Delivery</h1>
        <p className="text-sm text-slate-500">
          Track dispatches, carrier assignments, verified shipment timelines, proof of delivery, and buyer goods receipts.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "Dispatches", val: dispatches.length },
          { label: "Shipments", val: shipments.length },
          { label: "In Transit", val: shipments.filter((s) => s.status === "in_transit").length },
          { label: "Goods Receipts", val: receipts.length },
        ].map((k) => (
          <Card key={k.label} className="border-slate-200">
            <CardContent className="p-4">
              <div className="text-xs font-medium text-slate-500">{k.label}</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">{k.val}</div>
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
          <button type="button" onClick={() => setFeedback(null)}><X className="h-4 w-4" /></button>
        </div>
      )}

      <div className="flex w-fit flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-1">
        {[
          { id: "shipments", label: `Shipments (${shipments.length})`, icon: Truck },
          { id: "dispatches", label: `Dispatches (${dispatches.length})`, icon: Send },
          { id: "receipts", label: `Goods Receipts (${receipts.length})`, icon: PackageCheck },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as typeof tab)}
              className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
                tab === t.id ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" /> {t.label}
            </button>
          );
        })}
      </div>

      {tab === "shipments" && (
        <div className="space-y-3">
          {shipments.length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No shipments recorded yet.</CardContent></Card>
          ) : (
            shipments.map((s: ShipmentRecord) => (
              <Card key={s.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{s.shipment_reference}</span>
                      <Badge variant={statusVariant(s.status)} className="capitalize">{s.status.replace(/_/g, " ")}</Badge>
                      <Badge variant="default" className="uppercase text-[10px]">{s.transport_mode}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {s.origin || "Origin"} → {s.destination || "Destination"}
                      {s.tracking_number ? ` · Tracking: ${s.tracking_number}` : ""}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {s.status === "assignment_pending" && s.carrier_org_id === orgId && (
                      <Button size="sm" onClick={() => acceptMut.mutate(s.id)}>Accept Assignment</Button>
                    )}
                    <Button size="sm" variant="outline" onClick={() => setTrackId(s.id)}>
                      <MapPin className="h-3.5 w-3.5" /> Track
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "dispatches" && (
        <div className="space-y-3">
          {dispatches.length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No dispatches created yet.</CardContent></Card>
          ) : (
            dispatches.map((d: DispatchRecord) => (
              <Card key={d.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{d.dispatch_reference}</span>
                      <Badge variant={statusVariant(d.status)} className="capitalize">{d.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="text-xs text-slate-500">Dispatch date: {d.dispatch_date || "—"}</p>
                  </div>
                  {d.supplier_org_id === orgId && (
                    <div className="flex gap-2">
                      {d.status === "draft" && (
                        <Button size="sm" variant="outline" onClick={() => packMut.mutate(d.id)}>Mark Packed</Button>
                      )}
                      {["draft", "packed", "ready_for_dispatch"].includes(d.status) && (
                        <Button size="sm" onClick={() => sendMut.mutate(d.id)}><Send className="h-3.5 w-3.5" /> Dispatch</Button>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "receipts" && (
        <div className="space-y-3">
          {receipts.length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No goods receipts recorded yet.</CardContent></Card>
          ) : (
            receipts.map((g: GoodsReceiptRecord) => (
              <Card key={g.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{g.receipt_reference}</span>
                      <Badge variant={statusVariant(g.status)} className="capitalize">{g.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="text-xs text-slate-500">Receipt date: {g.receipt_date || "—"}</p>
                  </div>
                  {g.buyer_org_id === orgId && g.status === "draft" && (
                    <div className="flex gap-2">
                      <Button size="sm" onClick={() => confirmGrMut.mutate(g.id)}>
                        <CheckCircle2 className="h-3.5 w-3.5" /> Confirm Receipt
                      </Button>
                      <Button size="sm" variant="outline" className="text-red-600" onClick={() => rejectGrMut.mutate(g.id)}>
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {/* Tracking Timeline Modal */}
      {trackId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="max-h-[85vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-navy-900">Shipment Tracking</h2>
              <button type="button" onClick={() => setTrackId(null)}><X className="h-5 w-5 text-slate-400" /></button>
            </div>
            {trackingQ.isLoading ? (
              <p className="mt-4 text-sm text-slate-500">Loading tracking events...</p>
            ) : trackingQ.data ? (
              <div className="mt-4 space-y-4">
                <div className="rounded-xl border border-slate-200 bg-[#F7F8FA] p-3 text-xs">
                  {trackingQ.data.live_tracking_available && trackingQ.data.latest_location ? (
                    <p className="font-medium text-emerald-700">
                      Latest GPS ({trackingQ.data.latest_location.source}): {trackingQ.data.latest_location.latitude}, {trackingQ.data.latest_location.longitude}
                    </p>
                  ) : (
                    <p className="text-slate-600">
                      Live GPS tracking is unavailable. Showing verified shipment event history below.
                    </p>
                  )}
                </div>
                <div className="space-y-2">
                  {(trackingQ.data.events ?? []).map((ev) => (
                    <div key={ev.id} className="rounded-xl border border-slate-100 bg-white p-3 text-xs shadow-sm">
                      <div className="flex items-center justify-between font-semibold text-navy-900">
                        <span className="capitalize">{ev.event_type.replace(/_/g, " ")}</span>
                        <Badge variant="default" className="text-[10px] uppercase">{ev.event_source.replace(/_/g, " ")}</Badge>
                      </div>
                      <p className="mt-1 text-slate-600">{ev.description}</p>
                      <p className="mt-0.5 text-[11px] text-slate-400">
                        {ev.location_label ? `${ev.location_label} · ` : ""}
                        {ev.created_at ? new Date(ev.created_at).toLocaleString() : ""}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
