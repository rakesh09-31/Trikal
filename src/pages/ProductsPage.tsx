import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Loader2, Package, Plus, Search, X } from "lucide-react";
import { apiClient, type CatalogProduct } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function ProductsPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [mineOnly, setMineOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [industry, setIndustry] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [prodIndustry, setProdIndustry] = useState("");
  const [price, setPrice] = useState("");
  const [unit, setUnit] = useState("pcs");
  const [moq, setMoq] = useState("1");
  const [imageUrl, setImageUrl] = useState("");
  const [status, setStatus] = useState<"draft" | "published">("published");

  const productsQuery = useQuery({
    queryKey: ["products", orgId, mineOnly, search, industry],
    queryFn: () =>
      apiClient.listProducts(
        token,
        {
          mine_only: mineOnly || undefined,
          search: search.trim() || undefined,
          industry: industry.trim() || undefined,
        },
        orgId
      ),
    enabled: Boolean(token && orgId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiClient.createProduct(
        token,
        {
          sku: sku.trim(),
          name: name.trim(),
          description: description.trim() || null,
          industry: prodIndustry.trim() || null,
          price: price.trim() ? Number(price) : null,
          unit: unit.trim() || "pcs",
          minimum_order_quantity: Number(moq) || 1,
          image_urls: imageUrl.trim() ? [imageUrl.trim()] : [],
          status,
        },
        orgId
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["products"] });
      setModalOpen(false);
      setSku("");
      setName("");
      setDescription("");
      setPrice("");
      setImageUrl("");
      setError(null);
    },
    onError: (err: Error) => setError(err.message),
  });

  const archiveMutation = useMutation({
    mutationFn: (id: string) => apiClient.archiveProduct(token, id, orgId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["products"] }),
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    createMutation.mutate();
  }

  const products = productsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Product Catalog</h2>
          <p className="text-sm text-slate-500">
            Browse published industrial products or manage your organization&apos;s SKUs.
          </p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant={mineOnly ? "secondary" : "outline"} onClick={() => setMineOnly(!mineOnly)}>
            {mineOnly ? "My Products" : "All Products"}
          </Button>
          <Button size="sm" onClick={() => setModalOpen(true)}>
            <Plus className="h-4 w-4" />
            Add Product
          </Button>
        </div>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by product name, SKU, or manufacturer..."
            className="w-full rounded-xl border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <input
          value={industry}
          onChange={(e) => setIndustry(e.target.value)}
          placeholder="Filter industry..."
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
        />
      </div>

      {productsQuery.isLoading ? (
        <div className="flex items-center justify-center py-14 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading products...
        </div>
      ) : products.length === 0 ? (
        <Card>
          <CardContent className="py-14 text-center">
            <Package className="mx-auto h-8 w-8 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-navy-900">No products found</p>
            <p className="mt-1 text-xs text-slate-500">Add your first product SKU to get started.</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {products.map((p: CatalogProduct) => (
            <Card key={p.id} className="overflow-hidden">
              <div className="aspect-[4/3] bg-slate-100">
                {p.image_urls.length > 0 ? (
                  <img src={p.image_urls[0]} alt={p.name} loading="lazy" className="h-full w-full object-cover" />
                ) : (
                  <div className="flex h-full items-center justify-center text-slate-400">
                    <Package className="h-10 w-10" />
                  </div>
                )}
              </div>
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <CardTitle className="text-sm">{p.name}</CardTitle>
                    <CardDescription className="text-xs font-mono">{p.sku}</CardDescription>
                  </div>
                  <Badge variant={p.status === "published" ? "success" : "default"}>{p.status}</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600">
                <div className="flex justify-between">
                  <span>Supplier:</span>
                  <span className="font-medium text-navy-900">{p.company_name || "—"}</span>
                </div>
                <div className="flex justify-between">
                  <span>Indicative Price:</span>
                  <span className="font-semibold text-navy-900">
                    {p.price !== null ? `${formatCurrency(p.price, p.currency)} / ${p.unit}` : "On quote"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Available / MOQ:</span>
                  <span>
                    {p.available_quantity} / {p.minimum_order_quantity} {p.unit}
                  </span>
                </div>
                {p.organization_id === orgId && p.status !== "archived" && (
                  <Button
                    size="sm"
                    variant="outline"
                    className="mt-2 w-full"
                    onClick={() => archiveMutation.mutate(p.id)}
                  >
                    <Archive className="h-3.5 w-3.5" />
                    Archive
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-lg shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">Add Product</CardTitle>
              <Button variant="ghost" size="icon" onClick={() => setModalOpen(false)}>
                <X className="h-4 w-4" />
              </Button>
            </CardHeader>
            <CardContent>
              {error && <div className="mb-3 rounded bg-red-50 p-2.5 text-xs text-red-800">{error}</div>}
              <form onSubmit={handleSubmit} className="space-y-3 text-sm">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">SKU *</label>
                    <input required value={sku} onChange={(e) => setSku(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs font-mono" />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Product Name *</label>
                    <input required value={name} onChange={(e) => setName(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Description</label>
                  <textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Indicative Price</label>
                    <input type="number" min="0" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Unit</label>
                    <input value={unit} onChange={(e) => setUnit(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">MOQ</label>
                    <input type="number" min="0" value={moq} onChange={(e) => setMoq(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                  </div>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Industry</label>
                    <input value={prodIndustry} onChange={(e) => setProdIndustry(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Status</label>
                    <select value={status} onChange={(e) => setStatus(e.target.value as "draft" | "published")} className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs">
                      <option value="published">Published</option>
                      <option value="draft">Draft</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Product Image URL (optional)</label>
                  <input type="url" value={imageUrl} onChange={(e) => setImageUrl(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs" />
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <Button type="button" variant="outline" size="sm" onClick={() => setModalOpen(false)}>Cancel</Button>
                  <Button type="submit" size="sm" disabled={createMutation.isPending}>Save Product</Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
