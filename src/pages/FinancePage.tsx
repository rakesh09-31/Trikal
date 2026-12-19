import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownLeft,
  ArrowUpRight,
  Bell,
  CheckCircle2,
  CreditCard,
  FileText,
  ReceiptText,
  RotateCcw,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

type FinanceTab = "invoices" | "receivables" | "payables" | "payments" | "adjustments" | "reminders";

function money(val: number | undefined, currency = "INR") {
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency }).format(Number(val ?? 0));
  } catch {
    return `${currency} ${Number(val ?? 0).toFixed(2)}`;
  }
}

function statusVariant(status: string): "success" | "warning" | "critical" | "default" {
  if (["approved", "verified", "paid", "applied"].includes(status)) return "success";
  if (["partially_paid", "recorded", "pending_verification", "scheduled", "under_review"].includes(status)) return "warning";
  if (["overdue", "rejected", "reversed", "disputed", "cancelled"].includes(status)) return "critical";
  return "default";
}

export function FinancePage({ initialTab = "invoices" }: { initialTab?: FinanceTab }) {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [tab, setTab] = useState<FinanceTab>(initialTab);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);

  const arQ = useQuery({
    queryKey: ["fin-ar", orgId],
    queryFn: () => apiClient.getArSummary(token, "INR", orgId),
    enabled: Boolean(token && orgId),
  });
  const apQ = useQuery({
    queryKey: ["fin-ap", orgId],
    queryFn: () => apiClient.getApSummary(token, "INR", orgId),
    enabled: Boolean(token && orgId),
  });
  const invQ = useQuery({
    queryKey: ["fin-invoices", orgId],
    queryFn: () => apiClient.listFinancialInvoices(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const payQ = useQuery({
    queryKey: ["fin-payments", orgId],
    queryFn: () => apiClient.listFinancialPayments(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const adjQ = useQuery({
    queryKey: ["fin-adjustments", orgId],
    queryFn: () => apiClient.listAdjustments(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const remQ = useQuery({
    queryKey: ["fin-reminders", orgId],
    queryFn: () => apiClient.listReminders(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const refresh = () => {
    for (const k of ["fin-ar", "fin-ap", "fin-invoices", "fin-payments", "fin-adjustments", "fin-reminders"]) {
      void queryClient.invalidateQueries({ queryKey: [k] });
    }
  };

  const approveInvMut = useMutation({
    mutationFn: (id: string) => apiClient.approveFinancialInvoice(token, id, orgId),
    onSuccess: (r) => { setFeedback({ type: "ok", msg: `Approved invoice ${r.invoice_number}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const verifyPayMut = useMutation({
    mutationFn: (id: string) => apiClient.verifyFinancialPayment(token, id, orgId),
    onSuccess: (r) => { setFeedback({ type: "ok", msg: `Verified payment ${r.payment_reference}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const reversePayMut = useMutation({
    mutationFn: (id: string) => apiClient.reverseFinancialPayment(token, id, orgId),
    onSuccess: (r) => { setFeedback({ type: "ok", msg: `Reversed payment ${r.payment_reference}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const approveAdjMut = useMutation({
    mutationFn: (id: string) => apiClient.approveAdjustment(token, id, orgId),
    onSuccess: (r) => { setFeedback({ type: "ok", msg: `Approved ${r.note_number}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const ar = arQ.data;
  const ap = apQ.data;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Financial Management (INR)</h1>
        <p className="text-sm text-slate-500">
          Decimal-safe B2B invoicing, GST breakdown, Accounts Receivable &amp; Payable, verified payments, credit/debit notes, and dispute holds.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card className="border-slate-200">
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">Receivables (AR)</div>
            <div className="mt-1 text-xl font-bold text-emerald-700">{money(ar?.total_outstanding)}</div>
            <div className="text-[11px] text-slate-400">Overdue: {money(ar?.total_overdue)}</div>
          </CardContent>
        </Card>
        <Card className="border-slate-200">
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">Payables (AP)</div>
            <div className="mt-1 text-xl font-bold text-navy-900">{money(ap?.total_outstanding)}</div>
            <div className="text-[11px] text-slate-400">Overdue: {money(ap?.total_overdue)}</div>
          </CardContent>
        </Card>
        <Card className="border-slate-200">
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">Verified Received</div>
            <div className="mt-1 text-xl font-bold text-navy-900">{money(ar?.total_verified_paid)}</div>
          </CardContent>
        </Card>
        <Card className="border-slate-200">
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">Disputed Amount</div>
            <div className="mt-1 text-xl font-bold text-amber-600">{money((ar?.total_disputed ?? 0) + (ap?.total_disputed ?? 0))}</div>
          </CardContent>
        </Card>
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
          { id: "invoices", label: `Invoices (${(invQ.data ?? []).length})`, icon: FileText },
          { id: "receivables", label: "Receivables", icon: ArrowDownLeft },
          { id: "payables", label: "Payables", icon: ArrowUpRight },
          { id: "payments", label: `Payments (${(payQ.data ?? []).length})`, icon: CreditCard },
          { id: "adjustments", label: `Credit/Debit (${(adjQ.data ?? []).length})`, icon: ReceiptText },
          { id: "reminders", label: `Reminders (${(remQ.data ?? []).length})`, icon: Bell },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as FinanceTab)}
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                tab === t.id ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" /> {t.label}
            </button>
          );
        })}
      </div>

      {(tab === "invoices" || tab === "receivables" || tab === "payables") && (
        <div className="space-y-3">
          {((tab === "receivables" ? ar?.invoices : tab === "payables" ? ap?.invoices : invQ.data) ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No invoices in this view yet.</CardContent></Card>
          ) : (
            ((tab === "receivables" ? ar?.invoices : tab === "payables" ? ap?.invoices : invQ.data) ?? []).map((i) => (
              <Card key={i.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{i.invoice_number}</span>
                      <Badge variant={statusVariant(i.status)} className="capitalize">{i.status.replace(/_/g, " ")}</Badge>
                      <Badge variant={statusVariant(i.payment_status)} className="capitalize">{i.payment_status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Total: {money(i.total_amount, i.currency)} · Verified Paid: {money(i.verified_paid, i.currency)} · Outstanding: <span className="font-semibold text-navy-900">{money(i.outstanding_amount, i.currency)}</span>
                      {i.disputed_amount > 0 ? ` · Disputed: ${money(i.disputed_amount, i.currency)}` : ""}
                    </p>
                  </div>
                  {["draft", "submitted", "pending_verification"].includes(i.status) && (
                    <Button size="sm" onClick={() => approveInvMut.mutate(i.id)}>
                      <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                    </Button>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "payments" && (
        <div className="space-y-3">
          {(payQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No payments recorded yet.</CardContent></Card>
          ) : (
            (payQ.data ?? []).map((p) => (
              <Card key={p.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{p.payment_reference}</span>
                      <Badge variant={statusVariant(p.status)} className="capitalize">{p.status}</Badge>
                      <span className="text-xs uppercase text-slate-400">{p.payment_method.replace(/_/g, " ")}</span>
                    </div>
                    <p className="text-xs text-slate-500">
                      {money(p.amount, p.currency)} · Date: {p.payment_date || "—"}
                      {p.transaction_reference ? ` · Ref: ${p.transaction_reference}` : ""}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {p.status === "recorded" && (
                      <Button size="sm" onClick={() => verifyPayMut.mutate(p.id)}>
                        <CheckCircle2 className="h-3.5 w-3.5" /> Verify
                      </Button>
                    )}
                    {p.status !== "reversed" && (
                      <Button size="sm" variant="outline" onClick={() => reversePayMut.mutate(p.id)}>
                        <RotateCcw className="h-3.5 w-3.5" /> Reverse
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "adjustments" && (
        <div className="space-y-3">
          {(adjQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No credit or debit notes issued.</CardContent></Card>
          ) : (
            (adjQ.data ?? []).map((a) => (
              <Card key={a.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-navy-900">{a.note_number}</span>
                      <Badge variant={statusVariant(a.status)} className="capitalize">{a.status}</Badge>
                    </div>
                    <p className="text-xs text-slate-500">{a.note_type.replace(/_/g, " ")} · {money(a.amount, a.currency)} · {a.reason}</p>
                  </div>
                  {a.status === "draft" && (
                    <Button size="sm" onClick={() => approveAdjMut.mutate(a.id)}>Approve</Button>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "reminders" && (
        <div className="space-y-3">
          {(remQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No payment reminders scheduled.</CardContent></Card>
          ) : (
            (remQ.data ?? []).map((r) => (
              <Card key={r.id} className="border-slate-200">
                <CardContent className="flex items-center justify-between p-5">
                  <div className="text-xs text-slate-600">
                    Channel: <span className="font-semibold uppercase text-navy-900">{r.channel}</span> · Scheduled: {r.reminder_date}
                  </div>
                  <Badge variant={statusVariant(r.delivery_status)}>{r.delivery_status}</Badge>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}
    </div>
  );
}
