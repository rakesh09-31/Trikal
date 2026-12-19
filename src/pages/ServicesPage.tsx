import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, Loader2, Plus, X } from "lucide-react";
import { apiClient } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function ServicesPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("");
  const [industry, setIndustry] = useState("");
  const [description, setDescription] = useState("");
  const [startingPrice, setStartingPrice] = useState("");
  const [coverageArea, setCoverageArea] = useState("");

  const servicesQuery = useQuery({
    queryKey: ["services", orgId],
    queryFn: () => apiClient.listServices(token, {}, orgId),
    enabled: Boolean(token && orgId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiClient.createService(
        token,
        {
          name: name.trim(),
          service_category: category.trim() || null,
          industry: industry.trim() || null,
          description: description.trim() || null,
          starting_price: startingPrice.trim() ? Number(startingPrice) : null,
          coverage_area: coverageArea.trim() || null,
          status: "published",
        },
        orgId
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["services"] });
      setModalOpen(false);
      setName("");
      setCategory("");
      setDescription("");
      setStartingPrice("");
    },
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    createMutation.mutate();
  }

  const services = servicesQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Services Catalog</h2>
          <p className="text-sm text-slate-500">
            Industrial maintenance, logistics, machining, inspection, and consulting services.
          </p>
        </div>
        <Button size="sm" onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Service
        </Button>
      </div>

      {servicesQuery.isLoading ? (
        <div className="flex items-center justify-center py-12 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading services...
        </div>
      ) : services.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <Briefcase className="mx-auto h-8 w-8 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-navy-900">No services published yet</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {services.map((s) => (
            <Card key={s.id}>
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <CardTitle className="text-sm">{s.name}</CardTitle>
                    <CardDescription className="text-xs">{s.company_name || "—"}</CardDescription>
                  </div>
                  <Badge variant="success">{s.status}</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-1.5 text-xs text-slate-600">
                <p>{s.description || "No description provided."}</p>
                <div>Category: {s.service_category || "—"}</div>
                <div>Coverage: {s.coverage_area || "—"}</div>
                <div className="font-semibold text-navy-900">
                  {s.starting_price !== null
                    ? `Starting ${formatCurrency(s.starting_price, s.currency)}`
                    : "Custom Quote"}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-md shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">Add Service</CardTitle>
              <Button variant="ghost" size="icon" onClick={() => setModalOpen(false)}>
                <X className="h-4 w-4" />
              </Button>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-3 text-sm">
                <input required placeholder="Service name *" value={name} onChange={(e) => setName(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                <input placeholder="Service category" value={category} onChange={(e) => setCategory(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                <input placeholder="Industry" value={industry} onChange={(e) => setIndustry(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                <input placeholder="Coverage area" value={coverageArea} onChange={(e) => setCoverageArea(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                <input type="number" min="0" placeholder="Starting price (optional)" value={startingPrice} onChange={(e) => setStartingPrice(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                <textarea rows={2} placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                <div className="flex justify-end gap-2">
                  <Button type="button" variant="outline" size="sm" onClick={() => setModalOpen(false)}>Cancel</Button>
                  <Button type="submit" size="sm" disabled={createMutation.isPending}>Publish</Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
