import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { FileSpreadsheet, Search, ShoppingCart, Store, X } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, type MarketplaceProduct } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

function formatMoney(val: number | null | undefined, currency = "INR") {
  if (val == null) return "Quote only";
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency }).format(Number(val));
  } catch {
    return `${currency} ${Number(val).toFixed(2)}`;
  }
}

export function MarketplacePage() {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [search, setSearch] = useState("");
  const [methodFilter, setMethodFilter] = useState("");
  const [sort, setSort] = useState("newest");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [rfqTarget, setRfqTarget] = useState<MarketplaceProduct | null>(null);
  const [rfqQty, setRfqQty] = useState("10");
  const [rfqSpecs, setRfqSpecs] = useState("");

  const prodsQ = useQuery({
    queryKey: ["marketplace-products", search, methodFilter, sort, orgId],
    queryFn: () =>
      apiClient.listMarketplaceProducts(
        token,
        { search: search || undefined, purchase_method: methodFilter || undefined, sort },
        orgId
      ),
    enabled: Boolean(token && orgId),
  });

  const cartQ = useQuery({
    queryKey: ["marketplace-cart", orgId],
    queryFn: () => apiClient.getCart(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const addCartMut = useMutation({
    mutationFn: (productId: string) => apiClient.addToCart(token, productId, 1, orgId),
    onSuccess: () => {
      setFeedback({ type: "ok", msg: "Added to shopping cart." });
      void queryClient.invalidateQueries({ queryKey: ["marketplace-cart"] });
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const rfqMut = useMutation({
    mutationFn: () =>
      apiClient.submitMarketplaceRfq(
        token,
        { product_id: rfqTarget!.id, quantity: Number(rfqQty), specifications: rfqSpecs || undefined },
        orgId
      ),
    onSuccess: (r) => {
      setFeedback({ type: "ok", msg: `Quotation request ${r.rfq_number} sent to supplier.` });
      setRfqTarget(null);
      setRfqSpecs("");
    },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const items = prodsQ.data ?? [];
  const cartCount = (cartQ.data?.items ?? []).reduce((s, i) => s + i.quantity, 0);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Industrial B2B Marketplace</h1>
          <p className="text-sm text-slate-500">
            Discover and procure products from other registered manufacturers &amp; suppliers. Every company can buy and sell.
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/products">
            <Button variant="outline" size="sm">
              <Store className="h-4 w-4" /> My Products
            </Button>
          </Link>
          <Link to="/cart">
            <Button size="sm">
              <ShoppingCart className="h-4 w-4" /> Cart ({cartCount})
            </Button>
          </Link>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 rounded-2xl border border-slate-200 bg-white p-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products, materials, or suppliers..."
            className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-sm focus:border-navy-900 focus:outline-none"
          />
        </div>
        <select
          value={methodFilter}
          onChange={(e) => setMethodFilter(e.target.value)}
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
        >
          <option value="">All Purchase Methods</option>
          <option value="direct_purchase">Direct Purchase</option>
          <option value="rfq">Request for Quotation</option>
        </select>
        <select
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
        >
          <option value="newest">Recently Added</option>
          <option value="price_asc">Price: Low to High</option>
          <option value="price_desc">Price: High to Low</option>
          <option value="name">Product Name</option>
        </select>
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

      {prodsQ.isLoading ? (
        <Card><CardContent className="p-10 text-center text-sm text-slate-500">Loading marketplace products...</CardContent></Card>
      ) : items.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center text-sm text-slate-500">
            No published products from other companies match your filters yet.
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((p) => (
            <Card key={p.id} className="flex flex-col justify-between overflow-hidden border-slate-200">
              <div className="h-40 w-full bg-[#F7F8FA] flex items-center justify-center overflow-hidden">
                {p.image_urls?.[0] ? (
                  <img src={p.image_urls[0]} alt={p.name} className="h-full w-full object-cover" />
                ) : (
                  <Store className="h-10 w-10 text-slate-300" />
                )}
              </div>
              <CardContent className="flex flex-1 flex-col justify-between space-y-3 p-4">
                <div className="space-y-1">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-bold text-navy-900">{p.name}</h3>
                    <Badge variant="default" className="text-[10px] capitalize shrink-0">
                      {p.purchase_method.replace(/_/g, " ")}
                    </Badge>
                  </div>
                  <p className="text-xs font-medium text-emerald-700">{p.seller_name}</p>
                  {p.description && <p className="line-clamp-2 text-xs text-slate-500">{p.description}</p>}
                  <div className="pt-1 flex items-center justify-between text-sm">
                    <span className="font-bold text-navy-900">{formatMoney(p.price, p.currency)}</span>
                    <span className="text-xs text-slate-400">Stock: {p.available_quantity} {p.unit}</span>
                  </div>
                </div>
                <div className="flex gap-2 pt-2">
                  {(p.purchase_method === "direct_purchase" || p.purchase_method === "both") && (
                    <Button size="sm" className="flex-1" disabled={p.available_quantity <= 0 || addCartMut.isPending} onClick={() => addCartMut.mutate(p.id)}>
                      <ShoppingCart className="h-3.5 w-3.5" /> Add to Cart
                    </Button>
                  )}
                  {(p.purchase_method === "rfq" || p.purchase_method === "both") && (
                    <Button size="sm" variant="outline" className="flex-1" onClick={() => setRfqTarget(p)}>
                      <FileSpreadsheet className="h-3.5 w-3.5" /> Request Quote
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {rfqTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-navy-900">Request Quotation: {rfqTarget.name}</h2>
            <p className="text-xs text-slate-500">Seller: {rfqTarget.seller_name}</p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-600">Required Quantity *</label>
                <input type="number" min="1" value={rfqQty} onChange={(e) => setRfqQty(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Technical Specifications / Notes</label>
                <textarea rows={3} value={rfqSpecs} onChange={(e) => setRfqSpecs(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-200 p-2.5 text-sm" />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setRfqTarget(null)}>Cancel</Button>
              <Button disabled={Number(rfqQty) <= 0 || rfqMut.isPending} onClick={() => rfqMut.mutate()}>Submit RFQ</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
