import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import { FileSpreadsheet, Search, ShoppingCart, Sparkles, Store, X } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, type MarketplaceProduct } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { cardHoverMotion } from "@/lib/theme";

function formatMoney(val: number | null | undefined, currency = "INR") {
  if (val == null) return "Quote only";
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 0 }).format(
      Number(val)
    );
  } catch {
    return `${currency} ${Number(val).toFixed(2)}`;
  }
}

export function MarketplacePage() {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [search, setSearch] = useState(searchParams.get("q") ?? "");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [supplierFilter, setSupplierFilter] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [methodFilter, setMethodFilter] = useState("");
  const [sort, setSort] = useState("newest");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [detailTarget, setDetailTarget] = useState<MarketplaceProduct | null>(null);
  const [rfqTarget, setRfqTarget] = useState<MarketplaceProduct | null>(null);
  const [rfqQty, setRfqQty] = useState("10");
  const [rfqSpecs, setRfqSpecs] = useState("");

  const prodsQ = useQuery({
    queryKey: ["marketplace-products", search, categoryFilter, methodFilter, sort, orgId],
    queryFn: () =>
      apiClient.listMarketplaceProducts(
        token,
        {
          search: search || undefined,
          industry: categoryFilter || undefined,
          purchase_method: methodFilter || undefined,
          sort,
        },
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

  const rawItems = prodsQ.data ?? [];
  const suppliers = useMemo(
    () => Array.from(new Set(rawItems.map((i) => i.seller_name))).sort(),
    [rawItems]
  );

  const items = useMemo(() => {
    return rawItems.filter((p) => {
      if (supplierFilter && p.seller_name !== supplierFilter) return false;
      if (maxPrice && p.price != null && Number(p.price) > Number(maxPrice)) return false;
      return true;
    });
  }, [rawItems, supplierFilter, maxPrice]);

  const cartCount = (cartQ.data?.items ?? []).reduce((s, i) => s + i.quantity, 0);

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-purple-300">
            <Sparkles className="h-3.5 w-3.5" /> Verified &amp; Demo Industrial Procurement
          </div>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-white">
            Industrial B2B <span className="text-tracex-gradient">Marketplace</span>
          </h1>
          <p className="text-sm text-zinc-400">
            Procure industrial materials across categories. Every company can both buy and sell.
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
      <div className="grid gap-3 rounded-2xl border border-white/[0.09] bg-[#101014] p-3.5 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products, specs, or suppliers..."
            className="w-full rounded-xl border border-white/10 bg-[#0B0A10] py-2 pl-9 pr-3 text-sm text-white focus:border-purple-500 focus:outline-none"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-xl border border-white/10 bg-[#0B0A10] px-3 py-2 text-sm text-white"
        >
          <option value="">All Categories</option>
          <option value="Steel and metals">Steel and metals</option>
          <option value="Cement and construction materials">Cement &amp; construction</option>
          <option value="Electrical equipment">Electrical equipment</option>
          <option value="Motors and machinery">Motors and machinery</option>
          <option value="Pipes and fittings">Pipes and fittings</option>
          <option value="Fasteners and hardware">Fasteners and hardware</option>
          <option value="Chemicals and raw materials">Chemicals &amp; raw materials</option>
          <option value="Plastics and polymers">Plastics and polymers</option>
          <option value="Packaging materials">Packaging materials</option>
          <option value="Automotive components">Automotive components</option>
          <option value="Industrial tools">Industrial tools</option>
          <option value="Textile raw materials">Textile raw materials</option>
        </select>
        <select
          value={supplierFilter}
          onChange={(e) => setSupplierFilter(e.target.value)}
          className="rounded-xl border border-white/10 bg-[#0B0A10] px-3 py-2 text-sm text-white"
        >
          <option value="">All Suppliers</option>
          {suppliers.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select
          value={methodFilter}
          onChange={(e) => setMethodFilter(e.target.value)}
          className="rounded-xl border border-white/10 bg-[#0B0A10] px-3 py-2 text-sm text-white"
        >
          <option value="">All Purchase Methods</option>
          <option value="direct_purchase">Direct Purchase</option>
          <option value="rfq">Request for Quotation</option>
        </select>
        <div className="flex gap-2">
          <input
            type="number"
            min="0"
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            placeholder="Max ₹"
            className="w-24 rounded-xl border border-white/10 bg-[#0B0A10] px-2.5 py-2 text-sm text-white"
          />
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="flex-1 rounded-xl border border-white/10 bg-[#0B0A10] px-2.5 py-2 text-sm text-white"
          >
            <option value="newest">Newest</option>
            <option value="price_asc">Price ↑</option>
            <option value="price_desc">Price ↓</option>
            <option value="name">Name</option>
          </select>
        </div>
      </div>

      {feedback && (
        <div
          className={`flex items-center justify-between rounded-xl border px-4 py-3 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
              : "border-rose-500/30 bg-rose-500/10 text-rose-300"
          }`}
        >
          <span>{feedback.msg}</span>
          <button type="button" onClick={() => setFeedback(null)}><X className="h-4 w-4" /></button>
        </div>
      )}

      {prodsQ.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-80 animate-pulse rounded-2xl border border-white/[0.08] bg-[#101014]" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center text-sm text-zinc-400">
            No published products from other companies match your filters.
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((p) => (
            <motion.div key={p.id} {...cardHoverMotion}>
              <Card className="flex h-full flex-col justify-between overflow-hidden border-white/[0.09] transition-colors hover:border-purple-500/45">
                <div
                  onClick={() => setDetailTarget(p)}
                  className="relative h-44 w-full cursor-pointer overflow-hidden bg-[#0B0A10]"
                >
                  {p.image_urls?.[0] ? (
                    <img
                      src={p.image_urls[0]}
                      alt={p.name}
                      loading="lazy"
                      onError={(e) => {
                        (e.currentTarget as HTMLImageElement).style.display = "none";
                      }}
                      className="h-full w-full object-cover transition-transform duration-300 hover:scale-105"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center">
                      <Store className="h-10 w-10 text-zinc-600" />
                    </div>
                  )}
                  {p.is_demo && (
                    <span className="absolute right-2.5 top-2.5 rounded-full border border-purple-400/30 bg-black/75 px-2.5 py-0.5 text-[10px] font-bold text-purple-200 backdrop-blur">
                      DEMO
                    </span>
                  )}
                </div>
                <CardContent className="flex flex-1 flex-col justify-between space-y-3 p-4">
                  <div className="space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <h3
                        onClick={() => setDetailTarget(p)}
                        className="cursor-pointer font-bold text-white hover:text-purple-300"
                      >
                        {p.name}
                      </h3>
                      <Badge variant="navy" className="shrink-0 text-[10px] capitalize">
                        {p.purchase_method.replace(/_/g, " ")}
                      </Badge>
                    </div>
                    <p className="text-xs font-medium text-purple-300">{p.seller_name}</p>
                    {p.category_name && <p className="text-[11px] text-zinc-500">{p.category_name}</p>}
                    {p.description && <p className="line-clamp-2 text-xs text-zinc-400">{p.description}</p>}
                    <div className="flex items-center justify-between pt-1.5 text-sm">
                      <span className="font-bold text-white">
                        {formatMoney(p.price, p.currency)}{" "}
                        <span className="text-xs font-normal text-zinc-400">/ {p.unit}</span>
                      </span>
                      <span className="text-xs text-zinc-400">Stock: {p.available_quantity}</span>
                    </div>
                  </div>
                  <div className="flex gap-2 pt-2">
                    {(p.purchase_method === "direct_purchase" || p.purchase_method === "both") && (
                      <Button
                        size="sm"
                        className="flex-1"
                        disabled={p.available_quantity <= 0 || addCartMut.isPending}
                        onClick={() => addCartMut.mutate(p.id)}
                      >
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
            </motion.div>
          ))}
        </div>
      )}

      {detailTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-white/15 bg-[#101014] p-6 text-white shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold text-white">{detailTarget.name}</h2>
                <p className="text-xs font-medium text-purple-300">Supplier: {detailTarget.seller_name}</p>
              </div>
              <button type="button" onClick={() => setDetailTarget(null)} className="text-zinc-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            {detailTarget.image_urls?.[0] && (
              <img src={detailTarget.image_urls[0]} alt={detailTarget.name} className="mt-3 h-48 w-full rounded-xl object-cover" />
            )}
            <p className="mt-3 text-sm text-zinc-300">{detailTarget.description}</p>
            <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl border border-white/[0.08] bg-[#0B0A10] p-3 text-xs">
              <div><span className="text-zinc-400">Price:</span> <strong>{formatMoney(detailTarget.price, detailTarget.currency)} / {detailTarget.unit}</strong></div>
              <div><span className="text-zinc-400">Stock:</span> <strong>{detailTarget.available_quantity} {detailTarget.unit}</strong></div>
              <div><span className="text-zinc-400">MOQ:</span> <strong>{detailTarget.minimum_order_quantity ?? 1} {detailTarget.unit}</strong></div>
              <div><span className="text-zinc-400">Est. Delivery:</span> <strong>{detailTarget.lead_time_days ?? 5} days</strong></div>
            </div>
            {detailTarget.specifications && Object.keys(detailTarget.specifications).length > 0 && (
              <div className="mt-3">
                <div className="text-xs font-semibold text-zinc-300">Specifications</div>
                <div className="mt-1.5 grid grid-cols-2 gap-1.5 text-xs text-zinc-300">
                  {Object.entries(detailTarget.specifications).map(([k, v]) => (
                    <div key={k} className="rounded-lg border border-white/[0.06] bg-[#0B0A10] px-2.5 py-1.5">
                      <span className="capitalize text-zinc-500">{k.replace(/_/g, " ")}:</span> {String(v)}
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setDetailTarget(null)}>Close</Button>
              {(detailTarget.purchase_method === "direct_purchase" || detailTarget.purchase_method === "both") && (
                <Button onClick={() => { addCartMut.mutate(detailTarget.id); setDetailTarget(null); }}>
                  <ShoppingCart className="h-4 w-4" /> Add to Cart
                </Button>
              )}
            </div>
          </div>
        </div>
      )}

      {rfqTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-white/15 bg-[#101014] p-6 text-white shadow-2xl">
            <h2 className="text-lg font-bold text-white">Request Quotation: {rfqTarget.name}</h2>
            <p className="text-xs text-zinc-400">Seller: {rfqTarget.seller_name}</p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-zinc-300">Required Quantity *</label>
                <input
                  type="number"
                  min="1"
                  value={rfqQty}
                  onChange={(e) => setRfqQty(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-white/10 bg-[#0B0A10] p-2.5 text-sm text-white"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-zinc-300">Technical Specifications / Notes</label>
                <textarea
                  rows={3}
                  value={rfqSpecs}
                  onChange={(e) => setRfqSpecs(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-white/10 bg-[#0B0A10] p-2.5 text-sm text-white"
                />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setRfqTarget(null)}>Cancel</Button>
              <Button disabled={Number(rfqQty) <= 0 || rfqMut.isPending} onClick={() => rfqMut.mutate()}>
                Submit RFQ
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
