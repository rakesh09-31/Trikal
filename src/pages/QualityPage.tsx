import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertOctagon,
  CheckCircle2,
  ClipboardCheck,
  FileWarning,
  ShieldAlert,
  ShieldCheck,
  Unlock,
  Wrench,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

type QualityTab = "inspections" | "plans" | "ncrs" | "quarantine" | "capa" | "disputes";

function statusVariant(status: string): "success" | "warning" | "critical" | "default" {
  if (["passed", "closed", "resolved", "released", "effective"].includes(status)) return "success";
  if (["submitted", "conditional", "under_investigation", "resolution_proposed", "assigned", "in_progress"].includes(status))
    return "warning";
  if (["failed", "rejected", "critical", "quarantined", "ineffective", "escalated", "reopened"].includes(status))
    return "critical";
  return "default";
}

export function QualityPage({ initialTab = "inspections" }: { initialTab?: QualityTab }) {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [tab, setTab] = useState<QualityTab>(initialTab);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [showNewNcr, setShowNewNcr] = useState(false);
  const [ncrTitle, setNcrTitle] = useState("");
  const [ncrSeverity, setNcrSeverity] = useState<"minor" | "major" | "critical">("major");
  const [ncrQty, setNcrQty] = useState("1");

  const dashQ = useQuery({
    queryKey: ["quality-dashboard", orgId],
    queryFn: () => apiClient.getQualityDashboard(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const plansQ = useQuery({
    queryKey: ["quality-plans", orgId],
    queryFn: () => apiClient.listQualityPlans(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const inspQ = useQuery({
    queryKey: ["quality-inspections", orgId],
    queryFn: () => apiClient.listInspections(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const ncrQ = useQuery({
    queryKey: ["quality-ncrs", orgId],
    queryFn: () => apiClient.listNcrs(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const quarQ = useQuery({
    queryKey: ["quality-quarantines", orgId],
    queryFn: () => apiClient.listQuarantines(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const capaQ = useQuery({
    queryKey: ["quality-capas", orgId],
    queryFn: () => apiClient.listCapas(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const dispQ = useQuery({
    queryKey: ["quality-disputes", orgId],
    queryFn: () => apiClient.listDisputes(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const refresh = () => {
    for (const k of [
      "quality-dashboard",
      "quality-plans",
      "quality-inspections",
      "quality-ncrs",
      "quality-quarantines",
      "quality-capas",
      "quality-disputes",
    ]) {
      void queryClient.invalidateQueries({ queryKey: [k] });
    }
  };

  const approveInspMut = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "passed" | "failed" }) =>
      apiClient.approveInspection(token, id, decision, undefined, orgId),
    onSuccess: (r) => { setFeedback({ type: "ok", msg: `${r.inspection_reference} marked ${r.status}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const createNcrMut = useMutation({
    mutationFn: () =>
      apiClient.createNcr(
        token,
        { title: ncrTitle.trim(), severity: ncrSeverity, affected_quantity: Number(ncrQty) },
        orgId
      ),
    onSuccess: (r) => {
      setFeedback({ type: "ok", msg: `Created ${r.ncr_number}.` });
      setShowNewNcr(false);
      setNcrTitle("");
      refresh();
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const closeNcrMut = useMutation({
    mutationFn: (id: string) => apiClient.closeNcr(token, id, orgId),
    onSuccess: (r) => { setFeedback({ type: "ok", msg: `Closed ${r.ncr_number}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const releaseQuarMut = useMutation({
    mutationFn: (id: string) => apiClient.releaseQuarantine(token, id, "Approved by quality manager", orgId),
    onSuccess: () => { setFeedback({ type: "ok", msg: "Quarantined stock released back to available inventory." }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const verifyCapaMut = useMutation({
    mutationFn: ({ id, effective }: { id: string; effective: boolean }) =>
      apiClient.verifyCapa(token, id, effective, undefined, orgId),
    onSuccess: (r) => { setFeedback({ type: "ok", msg: `${r.capa_reference} verified as ${r.status}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const d = dashQ.data;
  const kpis = [
    { label: "Inspections", value: d?.total_inspections ?? 0 },
    { label: "Pending", value: d?.pending_inspections ?? 0 },
    { label: "Failed", value: d?.failed_inspections ?? 0 },
    { label: "Open NCRs", value: d?.open_ncrs ?? 0 },
    { label: "Quarantined Qty", value: d?.quarantined_quantity ?? 0 },
    { label: "Open CAPAs", value: d?.open_capas ?? 0 },
    { label: "Open Disputes", value: d?.open_disputes ?? 0 },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Quality, Compliance &amp; Disputes</h1>
          <p className="text-sm text-slate-500">
            Manage quality plans, inspections, NCRs, quarantined stock, CAPAs, and B2B dispute resolution.
          </p>
        </div>
        <Button size="sm" onClick={() => setShowNewNcr(true)}>
          <FileWarning className="h-4 w-4" /> Raise NCR
        </Button>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {kpis.map((k) => (
          <Card key={k.label} className="border-slate-200">
            <CardContent className="p-3.5">
              <div className="text-[11px] font-medium text-slate-500">{k.label}</div>
              <div className="mt-1 text-xl font-bold text-navy-900">{dashQ.isLoading ? "—" : k.value}</div>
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

      <div className="flex flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-1 w-fit">
        {[
          { id: "inspections", label: `Inspections (${(inspQ.data ?? []).length})`, icon: ClipboardCheck },
          { id: "plans", label: `Plans (${(plansQ.data ?? []).length})`, icon: ShieldCheck },
          { id: "ncrs", label: `NCRs (${(ncrQ.data ?? []).length})`, icon: FileWarning },
          { id: "quarantine", label: `Quarantine (${(quarQ.data ?? []).length})`, icon: ShieldAlert },
          { id: "capa", label: `CAPA (${(capaQ.data ?? []).length})`, icon: Wrench },
          { id: "disputes", label: `Disputes (${(dispQ.data ?? []).length})`, icon: AlertOctagon },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as QualityTab)}
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                tab === t.id ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" /> {t.label}
            </button>
          );
        })}
      </div>

      {tab === "inspections" && (
        <div className="space-y-3">
          {(inspQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No quality inspections recorded yet.</CardContent></Card>
          ) : (
            (inspQ.data ?? []).map((i) => (
              <Card key={i.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{i.inspection_reference}</span>
                      <Badge variant={statusVariant(i.status)} className="capitalize">{i.status}</Badge>
                    </div>
                    <p className="text-xs text-slate-500 capitalize">{i.inspection_type.replace(/_/g, " ")}</p>
                  </div>
                  {["draft", "submitted"].includes(i.status) && (
                    <div className="flex gap-2">
                      <Button size="sm" onClick={() => approveInspMut.mutate({ id: i.id, decision: "passed" })}>
                        <CheckCircle2 className="h-3.5 w-3.5" /> Pass
                      </Button>
                      <Button size="sm" variant="outline" className="text-red-600" onClick={() => approveInspMut.mutate({ id: i.id, decision: "failed" })}>
                        Fail
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "plans" && (
        <div className="space-y-3">
          {(plansQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No quality plans defined yet.</CardContent></Card>
          ) : (
            (plansQ.data ?? []).map((p) => (
              <Card key={p.id} className="border-slate-200">
                <CardContent className="flex items-center justify-between p-5">
                  <div>
                    <div className="font-mono text-sm font-bold text-navy-900">{p.plan_code} — {p.name}</div>
                    <p className="text-xs text-slate-500 capitalize">{p.inspection_stage.replace(/_/g, " ")} · {p.version_count} version(s)</p>
                  </div>
                  <Badge variant={p.is_active ? "success" : "default"}>{p.is_active ? "Active" : "Inactive"}</Badge>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "ncrs" && (
        <div className="space-y-3">
          {(ncrQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No nonconformance reports raised.</CardContent></Card>
          ) : (
            (ncrQ.data ?? []).map((n) => (
              <Card key={n.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{n.ncr_number}</span>
                      <Badge variant={statusVariant(n.severity)} className="uppercase text-[10px]">{n.severity}</Badge>
                      <Badge variant={statusVariant(n.status)} className="capitalize">{n.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">{n.title} · Qty: {n.affected_quantity}</p>
                  </div>
                  {n.status !== "closed" && (
                    <Button size="sm" variant="outline" onClick={() => closeNcrMut.mutate(n.id)}>Close NCR</Button>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "quarantine" && (
        <div className="space-y-3">
          {(quarQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No quarantined inventory.</CardContent></Card>
          ) : (
            (quarQ.data ?? []).map((q) => (
              <Card key={q.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-navy-900">Qty: {q.quantity}</span>
                      <Badge variant={statusVariant(q.status)} className="capitalize">{q.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="text-xs text-slate-500">{q.reason}</p>
                  </div>
                  {q.status !== "released" && (
                    <Button size="sm" variant="outline" onClick={() => releaseQuarMut.mutate(q.id)}>
                      <Unlock className="h-3.5 w-3.5" /> Release Stock
                    </Button>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "capa" && (
        <div className="space-y-3">
          {(capaQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No CAPA records created yet.</CardContent></Card>
          ) : (
            (capaQ.data ?? []).map((c) => (
              <Card key={c.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{c.capa_reference}</span>
                      <Badge variant={statusVariant(c.status)} className="capitalize">{c.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="text-xs text-slate-600">{c.problem_description}</p>
                  </div>
                  {c.status !== "closed" && (
                    <div className="flex gap-2">
                      <Button size="sm" onClick={() => verifyCapaMut.mutate({ id: c.id, effective: true })}>Mark Effective</Button>
                      <Button size="sm" variant="outline" onClick={() => verifyCapaMut.mutate({ id: c.id, effective: false })}>Ineffective</Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "disputes" && (
        <div className="space-y-3">
          {(dispQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No quality disputes open.</CardContent></Card>
          ) : (
            (dispQ.data ?? []).map((dp) => (
              <Card key={dp.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{dp.dispute_reference}</span>
                      <Badge variant={statusVariant(dp.status)} className="capitalize">{dp.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{dp.description}</p>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {showNewNcr && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-navy-900">Raise Nonconformance Report (NCR)</h2>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-600">Title *</label>
                <input value={ncrTitle} onChange={(e) => setNcrTitle(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" placeholder="e.g. Dimensional defect on shaft" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Severity</label>
                <select value={ncrSeverity} onChange={(e) => setNcrSeverity(e.target.value as typeof ncrSeverity)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm">
                  <option value="minor">Minor</option>
                  <option value="major">Major</option>
                  <option value="critical">Critical</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Affected Quantity</label>
                <input type="number" min="0" value={ncrQty} onChange={(e) => setNcrQty(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowNewNcr(false)}>Cancel</Button>
              <Button disabled={ncrTitle.trim().length < 2 || createNcrMut.isPending} onClick={() => createNcrMut.mutate()}>Create NCR</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
