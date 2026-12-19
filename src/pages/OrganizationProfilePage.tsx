import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Loader2, Save } from "lucide-react";
import { apiClient, type BusinessProfile } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const BUSINESS_ROLES = [
  "manufacturer",
  "supplier",
  "vendor",
  "distributor",
  "wholesaler",
  "retailer",
  "industrial_buyer",
  "msme",
  "logistics_provider",
  "service_provider",
  "enterprise",
  "other",
];

const splitCsv = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

export function OrganizationProfilePage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const isAdmin = activeOrganization?.role === "owner" || activeOrganization?.role === "admin";
  const queryClient = useQueryClient();

  const profileQuery = useQuery({
    queryKey: ["org-profile", orgId],
    queryFn: () => apiClient.getOrgProfile(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const [form, setForm] = useState<Partial<BusinessProfile>>({
    company_name: "",
    business_roles: [],
    is_discoverable: true,
  });
  const [productsMfg, setProductsMfg] = useState("");
  const [productsSup, setProductsSup] = useState("");
  const [services, setServices] = useState("");
  const [certs, setCerts] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    const p = profileQuery.data;
    if (!p) return;
    setForm(p);
    setProductsMfg((p.products_manufactured ?? []).join(", "));
    setProductsSup((p.products_supplied ?? []).join(", "));
    setServices((p.services_offered ?? []).join(", "));
    setCerts((p.certifications ?? []).join(", "));
  }, [profileQuery.data]);

  const saveMutation = useMutation({
    mutationFn: () =>
      apiClient.saveOrgProfile(
        token,
        {
          ...form,
          company_name: (form.company_name || activeOrganization?.organization_name || "").trim(),
          products_manufactured: splitCsv(productsMfg),
          products_supplied: splitCsv(productsSup),
          services_offered: splitCsv(services),
          certifications: splitCsv(certs),
        },
        orgId
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["org-profile", orgId] });
      setBanner({ type: "success", text: "Business profile saved." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  function toggleRole(role: string) {
    setForm((prev) => {
      const curr = prev.business_roles ?? [];
      return {
        ...prev,
        business_roles: curr.includes(role) ? curr.filter((r) => r !== role) : [...curr, role],
      };
    });
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setBanner(null);
    saveMutation.mutate();
  }

  if (profileQuery.isLoading) {
    return (
      <div className="flex items-center justify-center py-16 text-sm text-slate-500">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
        Loading business profile...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Organization Profile</h2>
          <p className="text-sm text-slate-500">
            Configure your B2B company identity, roles, capabilities, and network visibility.
          </p>
        </div>
        <Badge variant={form.verification_status === "verified" ? "success" : "warning"}>
          Verification: {form.verification_status ?? "unverified"}
        </Badge>
      </div>

      {banner && (
        <div
          className={`flex items-center gap-2 rounded-md border p-3 text-xs ${
            banner.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-red-200 bg-red-50 text-red-800"
          }`}
        >
          {banner.type === "success" ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
          <span>{banner.text}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-5">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Company Identity &amp; Roles</CardTitle>
            <CardDescription>
              Providing registration numbers does not automatically grant legal verification.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Company Name *</label>
                <input
                  required
                  disabled={!isAdmin}
                  value={form.company_name ?? ""}
                  onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Industry</label>
                <input
                  disabled={!isAdmin}
                  value={form.industry ?? ""}
                  onChange={(e) => setForm({ ...form, industry: e.target.value })}
                  placeholder="e.g. Manufacturing"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Business Description</label>
              <textarea
                rows={2}
                disabled={!isAdmin}
                value={form.description ?? ""}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
              />
            </div>

            <div>
              <label className="mb-2 block text-xs font-medium text-slate-700">Business Roles (select all that apply)</label>
              <div className="flex flex-wrap gap-2">
                {BUSINESS_ROLES.map((r) => {
                  const active = (form.business_roles ?? []).includes(r);
                  return (
                    <button
                      type="button"
                      key={r}
                      disabled={!isAdmin}
                      onClick={() => toggleRole(r)}
                      className={`rounded-full border px-3 py-1 text-xs font-medium capitalize transition-colors ${
                        active
                          ? "border-emerald-600 bg-emerald-50 text-emerald-800"
                          : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      {r.replace(/_/g, " ")}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">City</label>
                <input
                  disabled={!isAdmin}
                  value={form.city ?? ""}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">State</label>
                <input
                  disabled={!isAdmin}
                  value={form.state ?? ""}
                  onChange={(e) => setForm({ ...form, state: e.target.value })}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">GSTIN</label>
                <input
                  disabled={!isAdmin}
                  value={form.gstin ?? ""}
                  onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm disabled:bg-slate-100"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Products Manufactured (comma-separated)</label>
                <input
                  disabled={!isAdmin}
                  value={productsMfg}
                  onChange={(e) => setProductsMfg(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Services Offered (comma-separated)</label>
                <input
                  disabled={!isAdmin}
                  value={services}
                  onChange={(e) => setServices(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Products Supplied (comma-separated)</label>
                <input
                  disabled={!isAdmin}
                  value={productsSup}
                  onChange={(e) => setProductsSup(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Certifications (comma-separated)</label>
                <input
                  disabled={!isAdmin}
                  value={certs}
                  onChange={(e) => setCerts(e.target.value)}
                  placeholder="ISO 9001, IATF 16949"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                disabled={!isAdmin}
                checked={Boolean(form.is_discoverable)}
                onChange={(e) => setForm({ ...form, is_discoverable: e.target.checked })}
              />
              Allow other businesses to discover this profile in the Industry Network
            </label>

            {isAdmin && (
              <div className="pt-2">
                <Button type="submit" disabled={saveMutation.isPending}>
                  {saveMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                  Save Business Profile
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      </form>
    </div>
  );
}
