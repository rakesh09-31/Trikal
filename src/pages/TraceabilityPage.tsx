import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, FileCheck2, GitBranch, Layers, X } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

function statusVariant(status: string): "success" | "warning" | "critical" | "default" {
  if (status === "verified") return "success";
  if (["pending", "pending_verification", "not_applicable"].includes(status)) return "warning";
  if (["disputed", "rejected", "missing"].includes(status)) return "critical";
  return "default";
}

export function TraceabilityPage() {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [chainId, setChainId] = useState("");
  const [tab, setTab] = useState<"coverage" | "timeline" | "passports">("coverage");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);

  const chainsQ = useQuery({
    queryKey: ["chains-list-trace", orgId],
    queryFn: () => apiClient.listChains(token, { page_size: 50 }, orgId),
    enabled: Boolean(token && orgId),
  });
  const activeChainId = chainId || chainsQ.data?.items?.[0]?.id || "";

  const compQ = useQuery({
    queryKey: ["trace-comp", activeChainId, orgId],
    queryFn: () => apiClient.getEvidenceCompleteness(token, activeChainId, orgId),
    enabled: Boolean(token && orgId && activeChainId),
  });
  const timeQ = useQuery({
    queryKey: ["trace-time", activeChainId, orgId],
    queryFn: () => apiClient.getTraceabilityTimeline(token, activeChainId, orgId),
    enabled: Boolean(token && orgId && activeChainId),
  });
  const passQ = useQuery({
    queryKey: ["trace-pass", activeChainId, orgId],
    queryFn: () => apiClient.listPassportSnapshots(token, activeChainId, orgId),
    enabled: Boolean(token && orgId && activeChainId),
  });

  const genPassMut = useMutation({
    mutationFn: () => apiClient.generatePassportSnapshot(token, activeChainId, orgId),
    onSuccess: (p) => {
      setFeedback({ type: "ok", msg: `Generated snapshot ${p.passport_code} (SHA-256: ${p.pdf_sha256.slice(0, 12)}...).` });
      void queryClient.invalidateQueries({ queryKey: ["trace-pass"] });
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">End-to-End Business Traceability</h1>
          <p className="text-sm text-slate-500">
            Canonical evidence coverage, chronological cross-module timeline, and immutable versioned Evidence Passport snapshots.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={activeChainId}
            onChange={(e) => setChainId(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
          >
            {(chainsQ.data?.items ?? []).length === 0 ? (
              <option value="">No transactions yet</option>
            ) : (
              (chainsQ.data?.items ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.chain_code} — {c.title}</option>
              ))
            )}
          </select>
          <Button size="sm" disabled={!activeChainId || genPassMut.isPending} onClick={() => genPassMut.mutate()}>
            <FileCheck2 className="h-4 w-4" /> Snapshot Passport
          </Button>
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
          <button type="button" onClick={() => setFeedback(null)}><X className="h-4 w-4" /></button>
        </div>
      )}

      <div className="flex w-fit flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-1">
        {[
          { id: "coverage", label: "Evidence Coverage", icon: Layers },
          { id: "timeline", label: "Chronological Timeline", icon: Clock },
          { id: "passports", label: `Passport History (${(passQ.data ?? []).length})`, icon: GitBranch },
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

      {tab === "coverage" && compQ.data && (
        <div className="space-y-4">
          <Card className="border-slate-200">
            <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
              <div>
                <div className="text-xs font-medium text-slate-500">Completeness Score</div>
                <div className="text-3xl font-bold text-navy-900">{compQ.data.completeness_percent}%</div>
                <div className="text-[11px] text-slate-400">{compQ.data.formula}</div>
              </div>
              <Badge variant="success">
                <CheckCircle2 className="mr-1 h-3.5 w-3.5" /> {compQ.data.verified_categories} / {compQ.data.applicable_categories} Verified
              </Badge>
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {compQ.data.categories.map((c) => (
              <Card key={c.category} className="border-slate-200">
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold capitalize text-navy-900">{c.category}</span>
                    <Badge variant={statusVariant(c.status)} className="capitalize">{c.status.replace(/_/g, " ")}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">Available: {c.available} · Verified: {c.verified}</p>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {tab === "timeline" && (
        <div className="space-y-2">
          {(timeQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No canonical evidence events linked yet.</CardContent></Card>
          ) : (
            (timeQ.data ?? []).map((ev) => (
              <Card key={ev.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-2 p-4 text-xs">
                  <div>
                    <span className="font-semibold text-navy-900">{ev.title}</span>
                    <span className="ml-2 text-slate-400">({ev.source_module} · {ev.evidence_category})</span>
                    {ev.is_ai_generated && <Badge variant="warning" className="ml-2 text-[10px]">AI-Generated</Badge>}
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={statusVariant(ev.verification_status)} className="capitalize">{ev.verification_status}</Badge>
                    <span className="text-slate-400">{ev.event_timestamp ? new Date(ev.event_timestamp).toLocaleString() : ""}</span>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "passports" && (
        <div className="space-y-3">
          {(passQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No passport snapshots generated yet.</CardContent></Card>
          ) : (
            (passQ.data ?? []).map((p) => (
              <Card key={p.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4 text-xs">
                  <div>
                    <div className="font-mono text-sm font-bold text-navy-900">{p.passport_code}</div>
                    <p className="text-slate-500">Schema v{p.schema_version} · Completeness: {p.completeness_percent}%</p>
                    <p className="font-mono text-[10px] text-slate-400">SHA-256: {p.pdf_sha256}</p>
                  </div>
                  <span className="text-slate-400">{p.created_at ? new Date(p.created_at).toLocaleString() : ""}</span>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}
    </div>
  );
}
