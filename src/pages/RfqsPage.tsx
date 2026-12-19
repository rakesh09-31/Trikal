import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, CheckCircle2, FileSpreadsheet, Loader2, Send, Star, X } from "lucide-react";
import { apiClient, type RfqItem } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function RfqsPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [compareRfqId, setCompareRfqId] = useState<string | null>(null);
  const [quoteRfq, setQuoteRfq] = useState<RfqItem | null>(null);
  const [quoteRef, setQuoteRef] = useState("");
  const [itemDesc, setItemDesc] = useState("");
  const [itemQty, setItemQty] = useState("100");
  const [itemPrice, setItemPrice] = useState("500");
  const [leadTime, setLeadTime] = useState("14");
  const [banner, setBanner] = useState<string | null>(null);

  const rfqsQuery = useQuery({
    queryKey: ["rfqs", orgId],
    queryFn: () => apiClient.listRfqs(token, {}, orgId),
    enabled: Boolean(token && orgId),
  });

  const compareQuery = useQuery({
    queryKey: ["rfq-comparison", orgId, compareRfqId],
    queryFn: () => apiClient.getRfqComparison(token, compareRfqId!, orgId),
    enabled: Boolean(token && orgId && compareRfqId),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["rfqs"] });
    void queryClient.invalidateQueries({ queryKey: ["rfq-comparison"] });
  };

  const publishMutation = useMutation({
    mutationFn: (id: string) => apiClient.publishRfq(token, id, orgId),
    onSuccess: () => {
      invalidate();
      setBanner("RFQ published and open for quotations.");
    },
  });

  const quoteMutation = useMutation({
    mutationFn: () =>
      apiClient.submitQuotation(
        token,
        quoteRfq!.id,
        {
          reference_number: quoteRef.trim(),
          lead_time_days: Number(leadTime) || 14,
          submit_immediately: true,
          items: [{ description: itemDesc.trim() || quoteRfq!.title, quantity: Number(itemQty), unit_price: Number(itemPrice), tax_rate: 18 }],
        },
        orgId
      ),
    onSuccess: () => {
      invalidate();
      setQuoteRfq(null);
      setQuoteRef("");
      setBanner("Quotation submitted successfully.");
    },
  });

  const shortlistMutation = useMutation({
    mutationFn: ({ qid, val }: { qid: string; val: boolean }) => apiClient.toggleShortlist(token, qid, val, orgId),
    onSuccess: invalidate,
  });

  const awardMutation = useMutation({
    mutationFn: ({ rfqId, qid }: { rfqId: string; qid: string }) => apiClient.awardRfq(token, rfqId, qid, "Selected after comparison", orgId),
    onSuccess: () => {
      invalidate();
      setBanner("RFQ awarded and accepted quotation snapshot preserved.");
    },
  });

  function handleQuoteSubmit(e: FormEvent) {
    e.preventDefault();
    quoteMutation.mutate();
  }

  const rfqs = rfqsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-navy-900">RFQs &amp; Quotations</h2>
        <p className="text-sm text-slate-500">
          Manage Requests for Quotation, compare supplier offers, shortlist, and award.
        </p>
      </div>

      {banner && <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800"><CheckCircle2 className="h-4 w-4" />{banner}</div>}

      {rfqsQuery.isLoading ? (
        <div className="flex items-center justify-center py-12 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading RFQs...
        </div>
      ) : rfqs.length === 0 ? (
        <Card><CardContent className="py-12 text-center"><FileSpreadsheet className="mx-auto h-8 w-8 text-slate-400" /><p className="mt-2 text-sm font-medium text-navy-900">No RFQs available yet</p></CardContent></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {rfqs.map((rfq) => {
            const isOwner = rfq.organization_id === orgId;
            return (
              <Card key={rfq.id}>
                <CardHeader className="pb-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-sm">{rfq.rfq_code} — {rfq.title}</CardTitle>
                      <CardDescription className="text-xs">{rfq.buyer_name || "Buyer"} • {rfq.visibility}</CardDescription>
                    </div>
                    <Badge variant={rfq.status === "open" ? "success" : rfq.status === "awarded" ? "navy" : "default"}>{rfq.status}</Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-xs text-slate-600">
                  <p>{rfq.description || "No description."}</p>
                  <div className="flex flex-wrap gap-2">
                    {isOwner && rfq.status === "draft" && (
                      <Button size="sm" variant="outline" onClick={() => publishMutation.mutate(rfq.id)}>
                        <Send className="h-3.5 w-3.5" />
                        Publish RFQ
                      </Button>
                    )}
                    {isOwner && (
                      <Button size="sm" variant="secondary" onClick={() => setCompareRfqId(rfq.id)}>
                        Compare Quotes
                      </Button>
                    )}
                    {!isOwner && rfq.status === "open" && (
                      <Button size="sm" onClick={() => setQuoteRfq(rfq)}>
                        Submit Quotation
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* Comparison Modal */}
      {compareRfqId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="max-h-[85vh] w-full max-w-3xl overflow-auto shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="text-base">Quotation Comparison — {compareQuery.data?.rfq_code}</CardTitle>
                <CardDescription className="text-xs">{compareQuery.data?.summary.note}</CardDescription>
              </div>
              <Button variant="ghost" size="icon" onClick={() => setCompareRfqId(null)}><X className="h-4 w-4" /></Button>
            </CardHeader>
            <CardContent>
              {(compareQuery.data?.rows ?? []).length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-500">No quotations submitted yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {(compareQuery.data?.rows ?? []).map((row) => (
                    <div key={row.quotation_id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 text-xs">
                      <div>
                        <div className="font-semibold text-navy-900">{row.supplier_name} <span className="font-mono text-slate-400">({row.reference_number} v{row.version_number})</span></div>
                        <div className="text-slate-500">Total: <strong>{formatCurrency(row.total_amount, row.currency)}</strong> • Lead: {row.lead_time_days ?? "—"} days • Status: {row.status}</div>
                      </div>
                      <div className="flex gap-2">
                        <Button size="sm" variant="outline" onClick={() => shortlistMutation.mutate({ qid: row.quotation_id, val: !row.is_shortlisted })}>
                          <Star className={`h-3.5 w-3.5 ${row.is_shortlisted ? "fill-amber-400 text-amber-500" : ""}`} />
                          {row.is_shortlisted ? "Shortlisted" : "Shortlist"}
                        </Button>
                        {row.status !== "accepted" && row.status !== "rejected" && (
                          <Button size="sm" onClick={() => awardMutation.mutate({ rfqId: compareRfqId, qid: row.quotation_id })}>
                            <Award className="h-3.5 w-3.5" />
                            Award
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Submit Quotation Modal */}
      {quoteRfq && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-md shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">Quote for {quoteRfq.rfq_code}</CardTitle>
              <Button variant="ghost" size="icon" onClick={() => setQuoteRfq(null)}><X className="h-4 w-4" /></Button>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleQuoteSubmit} className="space-y-3 text-xs">
                <input required placeholder="Quotation Ref # *" value={quoteRef} onChange={(e) => setQuoteRef(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 font-mono" />
                <input placeholder="Line item description" value={itemDesc} onChange={(e) => setItemDesc(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2" />
                <div className="grid grid-cols-3 gap-2">
                  <input required type="number" min="1" placeholder="Qty" value={itemQty} onChange={(e) => setItemQty(e.target.value)} className="rounded border border-slate-300 px-2.5 py-2" />
                  <input required type="number" min="0" placeholder="Unit Price" value={itemPrice} onChange={(e) => setItemPrice(e.target.value)} className="rounded border border-slate-300 px-2.5 py-2" />
                  <input type="number" min="0" placeholder="Lead Days" value={leadTime} onChange={(e) => setLeadTime(e.target.value)} className="rounded border border-slate-300 px-2.5 py-2" />
                </div>
                <div className="flex justify-end gap-2">
                  <Button type="button" variant="outline" size="sm" onClick={() => setQuoteRfq(null)}>Cancel</Button>
                  <Button type="submit" size="sm" disabled={quoteMutation.isPending}>Submit Quote</Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
