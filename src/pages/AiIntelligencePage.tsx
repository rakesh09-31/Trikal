import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BarChart3,
  Bot,
  CheckCircle2,
  Send,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

type AiTab = "assistant" | "analytics" | "risks" | "predictions";

function sevVariant(sev: string): "success" | "warning" | "critical" | "default" {
  if (["critical", "high"].includes(sev)) return "critical";
  if (sev === "medium") return "warning";
  return "default";
}

export function AiIntelligencePage({ initialTab = "assistant" }: { initialTab?: AiTab }) {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [tab, setTab] = useState<AiTab>(initialTab);
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const overviewQ = useQuery({
    queryKey: ["ai-overview", orgId],
    queryFn: () => apiClient.getAnalyticsOverview(token, "INR", orgId),
    enabled: Boolean(token && orgId),
  });
  const risksQ = useQuery({
    queryKey: ["ai-risks", orgId],
    queryFn: () => apiClient.listAiRisks(token, "INR", orgId),
    enabled: Boolean(token && orgId),
  });
  const predsQ = useQuery({
    queryKey: ["ai-predictions", orgId],
    queryFn: () => apiClient.getAiPredictions(token, "INR", orgId),
    enabled: Boolean(token && orgId),
  });
  const convsQ = useQuery({
    queryKey: ["ai-convs", orgId],
    queryFn: () => apiClient.listAiConversations(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const msgsQ = useQuery({
    queryKey: ["ai-msgs", selectedConvId, orgId],
    queryFn: () => apiClient.listAiMessages(token, selectedConvId!, orgId),
    enabled: Boolean(token && orgId && selectedConvId),
  });

  const askMut = useMutation({
    mutationFn: async (qText: string) => {
      let cid = selectedConvId;
      if (!cid) {
        const c = await apiClient.createAiConversation(token, qText.slice(0, 60), orgId);
        cid = c.id;
        setSelectedConvId(cid);
      }
      return apiClient.askAiAssistant(token, cid, qText, "INR", orgId);
    },
    onSuccess: () => {
      setQuestion("");
      setErrMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["ai-convs"] });
      void queryClient.invalidateQueries({ queryKey: ["ai-msgs"] });
      void queryClient.invalidateQueries({ queryKey: ["ai-risks"] });
    },
    onError: (e: Error) => setErrMsg(e.message),
  });

  const riskActMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "acknowledge" | "dismiss" | "resolve" }) =>
      apiClient.actOnRisk(token, id, action, undefined, orgId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["ai-risks"] });
    },
  });

  const ov = overviewQ.data;
  const prompts = [
    "Give me a business health report and identify the five most important issues requiring attention.",
    "What is my total outstanding receivable?",
    "Which products are running low on stock?",
    "What approvals are waiting for me?",
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">AI Intelligence &amp; Analytics</h1>
        <p className="text-sm text-slate-500">
          Authorized tool-backed business assistant, BI metrics, explainable risk detection, and statistical insights. No autonomous financial or operational actions are ever executed.
        </p>
      </div>

      <div className="flex w-fit flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-1">
        {[
          { id: "assistant", label: "AI Assistant", icon: Bot },
          { id: "analytics", label: "Analytics", icon: BarChart3 },
          { id: "risks", label: `Risks (${(risksQ.data ?? []).length})`, icon: AlertTriangle },
          { id: "predictions", label: "Predictions", icon: TrendingUp },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as AiTab)}
              className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
                tab === t.id ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" /> {t.label}
            </button>
          );
        })}
      </div>

      {errMsg && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{errMsg}</div>}

      {tab === "assistant" && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="border-slate-200">
            <CardContent className="space-y-2 p-4">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-400">Suggested Questions</div>
              {prompts.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => askMut.mutate(p)}
                  className="w-full rounded-lg border border-slate-100 bg-[#F7F8FA] p-2.5 text-left text-xs text-navy-900 hover:bg-slate-100"
                >
                  {p}
                </button>
              ))}
              {(convsQ.data ?? []).length > 0 && (
                <div className="pt-3">
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400">Recent Chats</div>
                  <div className="mt-1.5 space-y-1">
                    {(convsQ.data ?? []).map((c) => (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => setSelectedConvId(c.id)}
                        className={`w-full truncate rounded-lg px-2.5 py-1.5 text-left text-xs ${
                          selectedConvId === c.id ? "bg-navy-900 text-white" : "hover:bg-slate-100"
                        }`}
                      >
                        {c.title}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="border-slate-200 lg:col-span-2">
            <CardContent className="flex h-[440px] flex-col p-4">
              <div className="flex-1 space-y-3 overflow-y-auto pr-1">
                {!selectedConvId || (msgsQ.data ?? []).length === 0 ? (
                  <div className="m-auto flex flex-col items-center justify-center py-12 text-center text-sm text-slate-400">
                    <Sparkles className="mb-2 h-8 w-8 text-emerald-500" />
                    Ask a natural-language question about your organization data.
                  </div>
                ) : (
                  (msgsQ.data ?? []).map((m) => (
                    <div
                      key={m.id}
                      className={`rounded-xl p-3 text-sm whitespace-pre-wrap ${
                        m.role === "user" ? "ml-10 bg-navy-900 text-white" : "mr-10 bg-[#F7F8FA] text-navy-900"
                      }`}
                    >
                      {m.content}
                      {m.sources.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1">
                          {m.sources.map((s) => (
                            <Badge key={s} variant="default" className="text-[10px] uppercase">{s}</Badge>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
              <div className="mt-3 flex gap-2 border-t border-slate-100 pt-3">
                <input
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter" && question.trim()) askMut.mutate(question.trim()); }}
                  placeholder="Ask about receivables, stock, risks, approvals..."
                  className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
                <Button disabled={!question.trim() || askMut.isPending} onClick={() => askMut.mutate(question.trim())}>
                  <Send className="h-4 w-4" />
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "analytics" && ov && (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {[
            { label: "Receivables (INR)", value: ov.financial.total_receivables },
            { label: "Payables (INR)", value: ov.financial.total_payables },
            { label: "Overdue AR", value: ov.financial.overdue_receivables },
            { label: "Low Stock SKUs", value: ov.inventory.low_stock_items },
            { label: "Delayed Production", value: ov.production.delayed_orders },
            { label: "Delayed Shipments", value: ov.logistics.delayed },
            { label: "Failed Inspections", value: ov.quality.failed_inspections },
            { label: "Open NCRs", value: ov.quality.open_ncrs },
            { label: "Pending Approvals", value: ov.collaboration.pending_approvals },
            { label: "Overdue Tasks", value: ov.collaboration.overdue_tasks },
          ].map((k) => (
            <Card key={k.label} className="border-slate-200">
              <CardContent className="p-4">
                <div className="text-xs font-medium text-slate-500">{k.label}</div>
                <div className="mt-1 text-2xl font-bold text-navy-900">{k.value}</div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {tab === "risks" && (
        <div className="space-y-3">
          {(risksQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No active risks detected from current records.</CardContent></Card>
          ) : (
            (risksQ.data ?? []).map((r) => (
              <Card key={r.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge variant={sevVariant(r.severity)} className="uppercase text-[10px]">{r.severity}</Badge>
                      <span className="text-sm font-bold text-navy-900">{r.title}</span>
                      <Badge variant="default" className="capitalize">{r.status}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{r.description}</p>
                    <p className="mt-0.5 text-[11px] font-mono text-slate-400">Rule: {r.detection_rule}</p>
                  </div>
                  {r.status === "open" && (
                    <div className="flex gap-2">
                      <Button size="sm" variant="outline" onClick={() => riskActMut.mutate({ id: r.id, action: "acknowledge" })}>
                        <CheckCircle2 className="h-3.5 w-3.5" /> Acknowledge
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => riskActMut.mutate({ id: r.id, action: "dismiss" })}>
                        Dismiss
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "predictions" && (
        <div className="space-y-3">
          {(predsQ.data ?? []).map((p) => (
            <Card key={p.metric} className="border-slate-200">
              <CardContent className="p-5">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-sm font-bold text-navy-900">{p.metric}</span>
                  <Badge variant={p.status === "available" ? "success" : "warning"}>{p.status.replace(/_/g, " ")}</Badge>
                </div>
                <p className="mt-1 text-xs text-slate-600">{p.message || `Value: ${p.value} (sample size: ${p.sample_size})`}</p>
                {p.limitations && <p className="mt-0.5 text-[11px] text-slate-400">{p.limitations}</p>}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
