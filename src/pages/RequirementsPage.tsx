import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardList, Loader2, Plus, Send, X } from "lucide-react";
import { apiClient } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function RequirementsPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [mineOnly, setMineOnly] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [industry, setIndustry] = useState("");
  const [quantity, setQuantity] = useState("");
  const [budget, setBudget] = useState("");
  const [location, setLocation] = useState("");
  const [description, setDescription] = useState("");
  const [banner, setBanner] = useState<string | null>(null);

  const reqsQuery = useQuery({
    queryKey: ["requirements", orgId, mineOnly],
    queryFn: () => apiClient.listRequirements(token, { mine_only: mineOnly || undefined }, orgId),
    enabled: Boolean(token && orgId),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["requirements"] });
    void queryClient.invalidateQueries({ queryKey: ["rfqs"] });
  };

  const createMutation = useMutation({
    mutationFn: () =>
      apiClient.createRequirement(
        token,
        {
          title: title.trim(),
          industry: industry.trim() || null,
          quantity: quantity ? Number(quantity) : null,
          target_budget: budget ? Number(budget) : null,
          delivery_location: location.trim() || null,
          description: description.trim() || null,
          visibility: "public",
        },
        orgId
      ),
    onSuccess: () => {
      invalidate();
      setModalOpen(false);
      setTitle("");
      setDescription("");
      setBanner("Requirement draft created.");
    },
  });

  const publishMutation = useMutation({
    mutationFn: (id: string) => apiClient.publishRequirement(token, id, orgId),
    onSuccess: () => {
      invalidate();
      setBanner("Requirement published to the network.");
    },
  });

  const toRfqMutation = useMutation({
    mutationFn: (req: { id: string; title: string; description: string | null; industry: string | null }) =>
      apiClient.createRfq(
        token,
        {
          requirement_id: req.id,
          title: req.title,
          description: req.description,
          industry: req.industry,
          visibility: "public",
        },
        orgId
      ),
    onSuccess: (rfq) => {
      invalidate();
      setBanner(`Draft RFQ ${rfq.rfq_code} created from requirement.`);
    },
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    createMutation.mutate();
  }

  const reqs = reqsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Requirements</h2>
          <p className="text-sm text-slate-500">
            Post purchasing requirements and convert them into supplier RFQs.
          </p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant={mineOnly ? "secondary" : "outline"} onClick={() => setMineOnly(!mineOnly)}>
            {mineOnly ? "My Requirements" : "All Requirements"}
          </Button>
          <Button size="sm" onClick={() => setModalOpen(true)}>
            <Plus className="h-4 w-4" />
            Post Requirement
          </Button>
        </div>
      </div>

      {banner && <div className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">{banner}</div>}

      {reqsQuery.isLoading ? (
        <div className="flex items-center justify-center py-12 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading requirements...
        </div>
      ) : reqs.length === 0 ? (
        <Card><CardContent className="py-12 text-center"><ClipboardList className="mx-auto h-8 w-8 text-slate-400" /><p className="mt-2 text-sm font-medium text-navy-900">No requirements posted yet</p></CardContent></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {reqs.map((r) => (
            <Card key={r.id}>
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <CardTitle className="text-sm">{r.title}</CardTitle>
                    <CardDescription className="text-xs">{r.company_name || "Buyer"} • {r.industry || "General"}</CardDescription>
                  </div>
                  <Badge variant={r.status === "published" ? "success" : "default"}>{r.status}</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600">
                <p>{r.description || "No details provided."}</p>
                <div className="flex flex-wrap gap-4">
                  {r.quantity !== null && <span>Qty: {r.quantity} {r.unit}</span>}
                  {r.target_budget !== null && <span>Budget: {formatCurrency(r.target_budget, r.currency)}</span>}
                  {r.delivery_location && <span>Location: {r.delivery_location}</span>}
                </div>
                {r.organization_id === orgId && (
                  <div className="flex gap-2 pt-2">
                    {r.status === "draft" && (
                      <Button size="sm" variant="outline" onClick={() => publishMutation.mutate(r.id)}>
                        <Send className="h-3.5 w-3.5" />
                        Publish
                      </Button>
                    )}
                    <Button size="sm" variant="secondary" onClick={() => toRfqMutation.mutate(r)}>
                      Create RFQ
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-md shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">Post Requirement</CardTitle>
              <Button variant="ghost" size="icon" onClick={() => setModalOpen(false)}><X className="h-4 w-4" /></Button>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-3 text-xs">
                <input required placeholder="Requirement title *" value={title} onChange={(e) => setTitle(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2" />
                <input placeholder="Industry" value={industry} onChange={(e) => setIndustry(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2" />
                <div className="grid grid-cols-2 gap-2">
                  <input type="number" min="0" placeholder="Quantity" value={quantity} onChange={(e) => setQuantity(e.target.value)} className="rounded border border-slate-300 px-3 py-2" />
                  <input type="number" min="0" placeholder="Target budget" value={budget} onChange={(e) => setBudget(e.target.value)} className="rounded border border-slate-300 px-3 py-2" />
                </div>
                <input placeholder="Delivery location" value={location} onChange={(e) => setLocation(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2" />
                <textarea rows={2} placeholder="Specifications / description" value={description} onChange={(e) => setDescription(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2" />
                <div className="flex justify-end gap-2">
                  <Button type="button" variant="outline" size="sm" onClick={() => setModalOpen(false)}>Cancel</Button>
                  <Button type="submit" size="sm" disabled={createMutation.isPending}>Save Draft</Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
