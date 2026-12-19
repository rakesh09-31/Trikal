import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  Building2,
  CheckCircle2,
  Edit3,
  ImagePlus,
  Package,
  Plus,
  Search,
  ShieldAlert,
  Trash2,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import {
  apiClient,
  type AdminMarketplaceCompany,
  type AdminMarketplaceProduct,
} from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

type Tab = "analytics" | "products" | "companies";

const CATEGORIES = [
  "Steel and metals",
  "Cement and construction materials",
  "Electrical equipment",
  "Motors and machinery",
  "Pipes and fittings",
  "Fasteners and hardware",
  "Chemicals and raw materials",
  "Plastics and polymers",
  "Packaging materials",
  "Automotive components",
  "Industrial tools",
  "Textile raw materials",
];

function formatINR(val: number | null | undefined) {
  if (val == null) return "Quote Only";
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(Number(val));
}

export function AdminMarketplacePage() {
  const { session, profile } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const isAdmin = Boolean(profile?.user?.is_platform_admin);

  const [tab, setTab] = useState<Tab>("analytics");
  const [search, setSearch] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [companyFilter, setCompanyFilter] = useState("");
  const [industryFilter, setIndustryFilter] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);

  // Add / Edit Product Modal State
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<AdminMarketplaceProduct | null>(null);
  const [formOrgId, setFormOrgId] = useState("");
  const [formSku, setFormSku] = useState("");
  const [formName, setFormName] = useState("");
  const [formDesc, setFormDesc] = useState("");
  const [formIndustry, setFormIndustry] = useState(CATEGORIES[0]);
  const [formUnit, setFormUnit] = useState("Unit");
  const [formPrice, setFormPrice] = useState("1000");
  const [formStock, setFormStock] = useState("50");
  const [formMoq, setFormMoq] = useState("1");
  const [formLeadDays, setFormLeadDays] = useState("4");
  const [formMethod, setFormMethod] = useState<"direct_purchase" | "rfq" | "both">("both");
  const [formStatus, setFormStatus] = useState<"published" | "unpublished" | "draft" | "archived">("published");
  const [formImageUrl, setFormImageUrl] = useState("");
  const [uploadingImg, setUploadingImg] = useState(false);

  const analyticsQ = useQuery({
    queryKey: ["admin-mkt-analytics"],
    queryFn: () => apiClient.getAdminMarketplaceAnalytics(token),
    enabled: Boolean(token && isAdmin),
  });

  const companiesQ = useQuery({
    queryKey: ["admin-mkt-companies", industryFilter, search],
    queryFn: () =>
      apiClient.listAdminMarketplaceCompanies(token, {
        industry: industryFilter || undefined,
        search: tab === "companies" && search ? search : undefined,
      }),
    enabled: Boolean(token && isAdmin),
  });

  const productsQ = useQuery({
    queryKey: ["admin-mkt-products", search, catFilter, companyFilter],
    queryFn: () =>
      apiClient.listAdminMarketplaceProducts(token, {
        search: search || undefined,
        category: catFilter || undefined,
        organization_id: companyFilter || undefined,
      }),
    enabled: Boolean(token && isAdmin),
  });

  const saveProductMut = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = {
        name: formName,
        description: formDesc || null,
        industry: formIndustry,
        material_type: formIndustry,
        unit: formUnit,
        price: formPrice ? Number(formPrice) : null,
        available_quantity: Number(formStock || 0),
        minimum_order_quantity: Number(formMoq || 1),
        lead_time_days: formLeadDays ? Number(formLeadDays) : null,
        purchase_method: formMethod,
        status: formStatus,
        image_urls: formImageUrl ? [formImageUrl] : [],
      };
      if (editing) {
        return apiClient.updateAdminMarketplaceProduct(token, editing.id, payload);
      }
      return apiClient.createAdminMarketplaceProduct(token, {
        ...payload,
        organization_id: formOrgId,
        sku: formSku,
        is_demo: true,
      });
    },
    onSuccess: () => {
      setFeedback({ type: "ok", msg: editing ? "Product updated." : "Product created." });
      setModalOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-products"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-analytics"] });
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const toggleProductStatusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiClient.updateAdminMarketplaceProduct(token, id, { status }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-products"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-analytics"] });
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const deleteProductMut = useMutation({
    mutationFn: (id: string) => apiClient.deleteAdminMarketplaceProduct(token, id),
    onSuccess: (r: { result: string }) => {
      setFeedback({ type: "ok", msg: `Product ${r.result}.` });
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-products"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-analytics"] });
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const toggleCompanyMut = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      apiClient.updateAdminCompanyStatus(token, id, is_active),
    onSuccess: () => {
      setFeedback({ type: "ok", msg: "Company status updated." });
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-companies"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-mkt-analytics"] });
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  async function handleImageUpload(file: File | undefined) {
    if (!file) return;
    setUploadingImg(true);
    try {
      const res = await apiClient.uploadAdminProductImage(token, file);
      setFormImageUrl(res.public_url);
      setFeedback({ type: "ok", msg: "Product image uploaded to Supabase Storage." });
    } catch (e) {
      setFeedback({ type: "err", msg: (e as Error).message });
    } finally {
      setUploadingImg(false);
    }
  }

  function openCreateModal() {
    setEditing(null);
    setFormOrgId(companiesQ.data?.[0]?.id ?? "");
    setFormSku(`ADMIN-${Date.now().toString().slice(-6)}`);
    setFormName("");
    setFormDesc("");
    setFormIndustry(CATEGORIES[0]);
    setFormUnit("Unit");
    setFormPrice("2500");
    setFormStock("100");
    setFormMoq("1");
    setFormLeadDays("4");
    setFormMethod("both");
    setFormStatus("published");
    setFormImageUrl("");
    setModalOpen(true);
  }

  function openEditModal(p: AdminMarketplaceProduct) {
    setEditing(p);
    setFormOrgId(p.organization_id);
    setFormSku(p.sku);
    setFormName(p.name);
    setFormDesc(p.description ?? "");
    setFormIndustry(p.category_name || p.industry || CATEGORIES[0]);
    setFormUnit(p.unit);
    setFormPrice(p.price != null ? String(p.price) : "");
    setFormStock(String(p.available_quantity ?? 0));
    setFormMoq(String(p.minimum_order_quantity ?? 1));
    setFormLeadDays(p.lead_time_days != null ? String(p.lead_time_days) : "4");
    setFormMethod(p.purchase_method || "both");
    setFormStatus(p.status);
    setFormImageUrl(p.image_urls?.[0] ?? "");
    setModalOpen(true);
  }

  if (!isAdmin) {
    return (
      <div className="mx-auto max-w-2xl py-16 text-center">
        <ShieldAlert className="mx-auto h-12 w-12 text-rose-500" />
        <h1 className="mt-4 text-xl font-bold text-slate-900">Platform Administrator Access Required</h1>
        <p className="mt-2 text-sm text-slate-600">
          Your account does not have platform administrator privileges. Normal company accounts cannot access or modify
          other companies&apos; marketplace listings.
        </p>
      </div>
    );
  }

  const analytics = analyticsQ.data;
  const products = productsQ.data ?? [];
  const companies = companiesQ.data ?? [];

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admin Marketplace Control Center</h1>
          <p className="text-sm text-slate-600">
            Manage all demo companies, product listings, images, pricing, stock, and marketplace analytics.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant={tab === "analytics" ? "default" : "outline"} onClick={() => setTab("analytics")}>
            <BarChart3 className="mr-1.5 h-4 w-4" /> Analytics
          </Button>
          <Button variant={tab === "products" ? "default" : "outline"} onClick={() => setTab("products")}>
            <Package className="mr-1.5 h-4 w-4" /> Products ({products.length})
          </Button>
          <Button variant={tab === "companies" ? "default" : "outline"} onClick={() => setTab("companies")}>
            <Building2 className="mr-1.5 h-4 w-4" /> Companies ({companies.length})
          </Button>
        </div>
      </div>

      {feedback && (
        <div
          className={`flex items-center justify-between rounded-lg border px-4 py-2.5 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          <span>{feedback.msg}</span>
          <button onClick={() => setFeedback(null)} className="ml-4 font-semibold">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {tab === "analytics" && analytics && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Card><CardContent className="p-4"><div className="text-xs text-slate-500">Total Companies</div><div className="mt-1 text-2xl font-bold">{analytics.total_companies}</div><div className="text-xs text-emerald-600">{analytics.active_companies} active</div></CardContent></Card>
            <Card><CardContent className="p-4"><div className="text-xs text-slate-500">Active Products</div><div className="mt-1 text-2xl font-bold">{analytics.total_active_products}</div><div className="text-xs text-slate-500">of {analytics.total_products} total</div></CardContent></Card>
            <Card><CardContent className="p-4"><div className="text-xs text-slate-500">Total Demo Orders</div><div className="mt-1 text-2xl font-bold">{analytics.total_demo_orders}</div></CardContent></Card>
            <Card><CardContent className="p-4"><div className="text-xs text-slate-500">Total RFQs</div><div className="mt-1 text-2xl font-bold">{analytics.total_rfqs}</div></CardContent></Card>
            <Card><CardContent className="p-4"><div className="text-xs text-slate-500">Demo Companies</div><div className="mt-1 text-2xl font-bold">{analytics.demo_companies}</div></CardContent></Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardContent className="p-5">
                <h2 className="mb-3 font-semibold text-slate-900">Products by Category</h2>
                <div className="space-y-2.5">
                  {analytics.products_by_category.map((row) => (
                    <div key={row.category} className="flex items-center justify-between text-sm">
                      <span className="text-slate-700">{row.category}</span>
                      <Badge variant="default">{row.count}</Badge>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-5">
                <h2 className="mb-3 font-semibold text-slate-900">Recently Added Products</h2>
                <div className="space-y-2.5">
                  {analytics.recently_added_products.map((p) => (
                    <div key={p.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-sm last:border-0">
                      <div>
                        <div className="font-medium text-slate-900">{p.name}</div>
                        <div className="text-xs text-slate-500">{p.company_name} · {p.category}</div>
                      </div>
                      <div className="text-right">
                        <div className="font-semibold text-slate-900">{formatINR(p.price)}</div>
                        <Badge variant={p.status === "published" ? "success" : "default"}>{p.status}</Badge>
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {tab === "products" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search products or SKU..."
                  className="rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm"
                />
              </div>
              <select
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
              >
                <option value="">All Categories</option>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
              <select
                value={companyFilter}
                onChange={(e) => setCompanyFilter(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
              >
                <option value="">All Companies</option>
                {companies.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
            <Button onClick={openCreateModal}>
              <Plus className="mr-1.5 h-4 w-4" /> Add Product
            </Button>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Company</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Price</th>
                  <th className="px-4 py-3">Stock</th>
                  <th className="px-4 py-3">Method</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {products.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <img
                          src={p.image_urls?.[0] || ""}
                          alt={p.name}
                          onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }}
                          className="h-10 w-14 rounded border border-slate-200 object-cover"
                        />
                        <div>
                          <div className="font-medium text-slate-900">{p.name}</div>
                          <div className="text-xs text-slate-500">{p.sku}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{p.company_name}</td>
                    <td className="px-4 py-3 text-slate-600">{p.category_name}</td>
                    <td className="px-4 py-3 font-medium">{formatINR(p.price)} / {p.unit}</td>
                    <td className="px-4 py-3">{p.available_quantity}</td>
                    <td className="px-4 py-3"><Badge variant="default">{p.purchase_method}</Badge></td>
                    <td className="px-4 py-3">
                      <Badge variant={p.status === "published" ? "success" : "warning"}>{p.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Button size="sm" variant="outline" onClick={() => openEditModal(p)}>
                          <Edit3 className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            toggleProductStatusMut.mutate({
                              id: p.id,
                              status: p.status === "published" ? "unpublished" : "published",
                            })
                          }
                        >
                          {p.status === "published" ? "Deactivate" : "Activate"}
                        </Button>
                        <Button size="sm" variant="destructive" onClick={() => deleteProductMut.mutate(p.id)}>
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "companies" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={industryFilter}
              onChange={(e) => setIndustryFilter(e.target.value)}
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Industries</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {companies.map((c: AdminMarketplaceCompany) => (
              <Card key={c.id}>
                <CardContent className="space-y-3 p-5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-3">
                      {c.logo_url && (
                        <img src={c.logo_url} alt={c.name} className="h-10 w-10 rounded-lg border border-slate-200" />
                      )}
                      <div>
                        <div className="font-semibold text-slate-900">{c.name}</div>
                        <div className="text-xs text-slate-500">@{c.username || "org"} · {c.industry}</div>
                      </div>
                    </div>
                    <Badge variant={c.is_active ? "success" : "critical"}>{c.is_active ? "Active" : "Suspended"}</Badge>
                  </div>
                  <div className="text-xs text-slate-600 space-y-1">
                    <div>GSTIN: {c.gstin || "N/A"} · Status: <span className="font-semibold uppercase">{c.verification_status}</span></div>
                    <div>{c.city}, {c.state} · {c.contact_email}</div>
                    <div>Products: {c.active_product_count} active / {c.product_count} total · Orders: {c.order_activity_count}</div>
                  </div>
                  <div className="flex items-center justify-between pt-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setCompanyFilter(c.id);
                        setTab("products");
                      }}
                    >
                      View Products
                    </Button>
                    <Button
                      size="sm"
                      variant={c.is_active ? "destructive" : "default"}
                      onClick={() => toggleCompanyMut.mutate({ id: c.id, is_active: !c.is_active })}
                    >
                      {c.is_active ? "Suspend" : "Activate"}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">{editing ? "Edit Product" : "Add Marketplace Product"}</h2>
              <button onClick={() => setModalOpen(false)}><X className="h-5 w-5 text-slate-500" /></button>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {!editing && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Company</label>
                  <select value={formOrgId} onChange={(e) => setFormOrgId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm">
                    {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </div>
              )}
              {!editing && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">SKU</label>
                  <input value={formSku} onChange={(e) => setFormSku(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
                </div>
              )}
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Product Name</label>
                <input value={formName} onChange={(e) => setFormName(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Category</label>
                <select value={formIndustry} onChange={(e) => setFormIndustry(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm">
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Unit</label>
                <input value={formUnit} onChange={(e) => setFormUnit(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Price (INR)</label>
                <input type="number" value={formPrice} onChange={(e) => setFormPrice(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Available Stock</label>
                <input type="number" value={formStock} onChange={(e) => setFormStock(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Purchase Method</label>
                <select value={formMethod} onChange={(e) => setFormMethod(e.target.value as "direct_purchase" | "rfq" | "both")} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm">
                  <option value="both">Both (Direct + RFQ)</option>
                  <option value="direct_purchase">Direct Purchase</option>
                  <option value="rfq">RFQ Only</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Status</label>
                <select value={formStatus} onChange={(e) => setFormStatus(e.target.value as "published" | "unpublished" | "draft" | "archived")} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm">
                  <option value="published">Published</option>
                  <option value="unpublished">Unpublished</option>
                  <option value="draft">Draft</option>
                  <option value="archived">Archived</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Product Image (Upload or URL)</label>
                <div className="flex items-center gap-2">
                  <input value={formImageUrl} onChange={(e) => setFormImageUrl(e.target.value)} placeholder="https://..." className="flex-1 rounded-lg border border-slate-200 px-3 py-2 text-sm" />
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium hover:bg-slate-100">
                    <ImagePlus className="h-4 w-4" />
                    {uploadingImg ? "Uploading..." : "Upload"}
                    <input type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml" className="hidden" onChange={(e) => void handleImageUpload(e.target.files?.[0])} />
                  </label>
                </div>
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Description</label>
                <textarea rows={3} value={formDesc} onChange={(e) => setFormDesc(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
              <Button onClick={() => saveProductMut.mutate()} disabled={saveProductMut.isPending || !formName.trim()}>
                <CheckCircle2 className="mr-1.5 h-4 w-4" />
                {saveProductMut.isPending ? "Saving..." : "Save Product"}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
