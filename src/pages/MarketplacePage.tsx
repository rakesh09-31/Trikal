import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ChevronLeft,
  ChevronRight,
  FileSpreadsheet,
  MapPin,
  Search,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  Store,
  Truck,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, type MarketplaceProduct } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { cardHoverMotion } from "@/lib/theme";

const PAGE_SIZE = 12;

function formatMoney(val: number | null | undefined, currency = "INR") {
  if (val == null) return "Quote only";
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(Number(val));
  } catch {
    return `${currency} ${Number(val).toFixed(2)}`;
  }
}

function ProductImage({
  src,
  alt,
  className,
}: {
  src?: string;
  alt: string;
  className: string;
}) {
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (!src || failed) {
    return (
      <div className="flex h-full w-full items-center justify-center bg-[#0B0A10] text-zinc-600">
        <Store className="h-10 w-10" />
      </div>
    );
  }
  return (
    <img
      src={src}
      alt={alt}
      loading="lazy"
      onError={() => setFailed(true)}
      className={className}
    />
  );
}

function SupplierBadge({ product }: { product: MarketplaceProduct }) {
  const status = (product.seller_verification_status || "").toLowerCase();
  if (product.is_demo || status === "demo") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/35 bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold text-amber-200 backdrop-blur">
        DEMO
      </span>
    );
  }
  if (status === "verified") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/35 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-200 backdrop-blur">
        <ShieldCheck className="h-3 w-3" /> VERIFIED
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-black/70 px-2 py-0.5 text-[10px] font-semibold text-zinc-300 backdrop-blur">
      SUPPLIER
    </span>
  );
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
  const [locationFilter, setLocationFilter] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [methodFilter, setMethodFilter] = useState("");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);

  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [detailTarget, setDetailTarget] = useState<MarketplaceProduct | null>(null);
  const [activeImageIdx, setActiveImageIdx] = useState(0);
  const [rfqTarget, setRfqTarget] = useState<MarketplaceProduct | null>(null);
  const [rfqQty, setRfqQty] = useState("10");
  const [rfqSpecs, setRfqSpecs] = useState("");

  useEffect(() => {
    setPage(1);
  }, [search, categoryFilter, supplierFilter, locationFilter, inStockOnly, minPrice, maxPrice, methodFilter, sort]);

  useEffect(() => {
    setActiveImageIdx(0);
  }, [detailTarget?.id]);

  const prodsQ = useQuery({
    queryKey: [
      "marketplace-products",
      search,
      categoryFilter,
      locationFilter,
      inStockOnly,
      minPrice,
      maxPrice,
      methodFilter,
      sort,
      orgId,
    ],
    queryFn: () =>
      apiClient.listMarketplaceProducts(
        token,
        {
          search: search || undefined,
          industry: categoryFilter || undefined,
          location: locationFilter || undefined,
          in_stock: inStockOnly ? true : undefined,
          min_price: minPrice ? Number(minPrice) : undefined,
          max_price: maxPrice ? Number(maxPrice) : undefined,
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
    mutationFn: ({ productId, qty }: { productId: string; qty: number }) =>
      apiClient.addToCart(token, productId, qty, orgId),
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
  const locations = useMemo(
    () =>
      Array.from(
        new Set(rawItems.map((i) => i.seller_location).filter((v): v is string => Boolean(v)))
      ).sort(),
    [rawItems]
  );

  const filteredItems = useMemo(() => {
    return rawItems.filter((p) => {
      if (supplierFilter && p.seller_name !== supplierFilter) return false;
      return true;
    });
  }, [rawItems, supplierFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredItems.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageItems = filteredItems.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const relatedProducts = useMemo(() => {
    if (!detailTarget) return [];
    return rawItems
      .filter(
        (p) =>
          p.id !== detailTarget.id &&
          (p.category_name === detailTarget.category_name || p.industry === detailTarget.industry)
      )
      .slice(0, 3);
  }, [detailTarget, rawItems]);

  const cartCount = (cartQ.data?.items ?? []).reduce((s, i) => s + i.quantity, 0);

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-purple-300">
            <Sparkles className="h-3.5 w-3.5" /> Industrial B2B Procurement Catalog
          </div>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-white">
            Industrial B2B <span className="text-tracex-gradient">Marketplace</span>
          </h1>
          <p className="text-sm text-zinc-400">
            {filteredItems.length} listing{filteredItems.length === 1 ? "" : "s"} available from other companies.
            Demo listings are clearly labeled.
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
      <div className="space-y-3 rounded-2xl border border-white/[0.09] bg-[#101014] p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search products, SKU, brand, specs, or supplier..."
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
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <select
            value={locationFilter}
            onChange={(e) => setLocationFilter(e.target.value)}
            className="rounded-xl border border-white/10 bg-[#0B0A10] px-3 py-2 text-sm text-white"
          >
            <option value="">All Locations</option>
            {locations.map((loc) => (
              <option key={loc} value={loc}>
                {loc}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={methodFilter}
            onChange={(e) => setMethodFilter(e.target.value)}
            className="rounded-xl border border-white/10 bg-[#0B0A10] px-3 py-1.5 text-xs text-white"
          >
            <option value="">All Purchase Methods</option>
            <option value="direct_purchase">Direct Purchase</option>
            <option value="rfq">Request for Quotation</option>
          </select>
          <input
            type="number"
            min="0"
            value={minPrice}
            onChange={(e) => setMinPrice(e.target.value)}
            placeholder="Min ₹"
            className="w-24 rounded-xl border border-white/10 bg-[#0B0A10] px-2.5 py-1.5 text-xs text-white"
          />
          <input
            type="number"
            min="0"
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            placeholder="Max ₹"
            className="w-24 rounded-xl border border-white/10 bg-[#0B0A10] px-2.5 py-1.5 text-xs text-white"
          />
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="rounded-xl border border-white/10 bg-[#0B0A10] px-3 py-1.5 text-xs text-white"
          >
            <option value="newest">Sort: Newest</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="name">Name: A to Z</option>
          </select>
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={inStockOnly}
              onChange={(e) => setInStockOnly(e.target.checked)}
              className="rounded border-white/20"
            />
            In stock only
          </label>
          {(search || categoryFilter || supplierFilter || locationFilter || methodFilter || minPrice || maxPrice || inStockOnly) && (
            <button
              type="button"
              onClick={() => {
                setSearch("");
                setCategoryFilter("");
                setSupplierFilter("");
                setLocationFilter("");
                setMethodFilter("");
                setMinPrice("");
                setMaxPrice("");
                setInStockOnly(false);
              }}
              className="ml-auto text-xs font-medium text-purple-400 hover:text-purple-300"
            >
              Clear filters
            </button>
          )}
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
          <button type="button" onClick={() => setFeedback(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {prodsQ.error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {(prodsQ.error as Error).message}
        </div>
      )}

      {prodsQ.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-96 animate-pulse rounded-2xl border border-white/[0.08] bg-[#101014]" />
          ))}
        </div>
      ) : pageItems.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center text-sm text-zinc-400">
            No published products from other companies match your filters.
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {pageItems.map((p) => {
              const inStock = Number(p.available_quantity) > 0;
              return (
                <motion.div key={p.id} {...cardHoverMotion}>
                  <Card className="flex h-full flex-col justify-between overflow-hidden border-white/[0.09] transition-colors hover:border-purple-500/45">
                    <div
                      onClick={() => setDetailTarget(p)}
                      className="relative h-48 w-full cursor-pointer overflow-hidden bg-[#0B0A10]"
                    >
                      <ProductImage
                        src={p.image_urls?.[0]}
                        alt={p.name}
                        className="h-full w-full object-cover transition-transform duration-300 hover:scale-105"
                      />
                      <div className="absolute right-2.5 top-2.5 flex items-center gap-1.5">
                        <SupplierBadge product={p} />
                      </div>
                      <span
                        className={`absolute bottom-2.5 left-2.5 rounded-full px-2 py-0.5 text-[10px] font-semibold backdrop-blur ${
                          inStock
                            ? "border border-emerald-400/30 bg-black/70 text-emerald-300"
                            : "border border-rose-400/30 bg-black/70 text-rose-300"
                        }`}
                      >
                        {inStock ? `In Stock (${p.available_quantity} ${p.unit})` : "Out of Stock"}
                      </span>
                    </div>

                    <CardContent className="flex flex-1 flex-col justify-between space-y-3 p-4">
                      <div className="space-y-1.5">
                        <div className="flex items-start justify-between gap-2">
                          <h3
                            onClick={() => setDetailTarget(p)}
                            className="cursor-pointer font-bold leading-snug text-white hover:text-purple-300"
                          >
                            {p.name}
                          </h3>
                          <Badge variant="navy" className="shrink-0 text-[10px] capitalize">
                            {p.purchase_method.replace(/_/g, " ")}
                          </Badge>
                        </div>

                        <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
                          <span className="font-medium text-purple-300">{p.seller_name}</span>
                          {p.seller_location && (
                            <span className="inline-flex items-center gap-0.5 text-zinc-500">
                              <MapPin className="h-3 w-3" /> {p.seller_location}
                            </span>
                          )}
                        </div>

                        <div className="text-[11px] text-zinc-500">
                          {p.category_name}
                          {p.brand ? ` · Brand: ${p.brand}` : ""}
                          {p.sku ? ` · ${p.sku}` : ""}
                        </div>

                        {p.description && (
                          <p className="line-clamp-2 text-xs text-zinc-400">{p.description}</p>
                        )}

                        <div className="flex items-end justify-between pt-1.5">
                          <div>
                            <div className="text-base font-extrabold text-white">
                              {formatMoney(p.price, p.currency)}{" "}
                              <span className="text-xs font-normal text-zinc-400">/ {p.unit}</span>
                            </div>
                            <div className="text-[10px] text-zinc-500">
                              MOQ: {p.minimum_order_quantity ?? 1} {p.unit}
                              {p.tax_rate != null ? ` · +${p.tax_rate}% GST` : ""}
                            </div>
                          </div>
                          {p.lead_time_days != null && (
                            <span className="inline-flex items-center gap-1 text-[11px] text-zinc-400">
                              <Truck className="h-3 w-3" /> {p.lead_time_days}d
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="flex flex-wrap gap-2 pt-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setDetailTarget(p)}
                          className="flex-1"
                        >
                          View Details
                        </Button>
                        {(p.purchase_method === "direct_purchase" || p.purchase_method === "both") && (
                          <Button
                            size="sm"
                            className="flex-1"
                            disabled={!inStock || addCartMut.isPending}
                            onClick={() =>
                              addCartMut.mutate({
                                productId: p.id,
                                qty: Math.max(1, Number(p.minimum_order_quantity ?? 1)),
                              })
                            }
                          >
                            <ShoppingCart className="h-3.5 w-3.5" /> Add
                          </Button>
                        )}
                        {p.purchase_method === "rfq" && (
                          <Button
                            size="sm"
                            className="flex-1"
                            onClick={() => {
                              setRfqTarget(p);
                              setRfqQty(String(Math.max(1, Number(p.minimum_order_quantity ?? 1))));
                            }}
                          >
                            <FileSpreadsheet className="h-3.5 w-3.5" /> RFQ
                          </Button>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                </motion.div>
              );
            })}
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-2">
              <Button
                variant="outline"
                size="sm"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" /> Prev
              </Button>
              <span className="text-xs text-zinc-400">
                Page {safePage} of {totalPages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          )}
        </>
      )}

      {/* Detailed Product Modal */}
      {detailTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-white/15 bg-[#101014] p-6 text-white shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <SupplierBadge product={detailTarget} />
                  <span className="text-xs text-zinc-400">{detailTarget.category_name}</span>
                  {detailTarget.sku && (
                    <span className="text-xs text-zinc-500">SKU: {detailTarget.sku}</span>
                  )}
                </div>
                <h2 className="text-xl font-bold text-white">{detailTarget.name}</h2>
              </div>
              <button
                type="button"
                onClick={() => setDetailTarget(null)}
                className="text-zinc-400 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 grid gap-6 md:grid-cols-2">
              {/* Image Gallery */}
              <div className="space-y-2">
                <div className="h-64 w-full overflow-hidden rounded-xl border border-white/10 bg-[#0B0A10]">
                  <ProductImage
                    src={detailTarget.image_urls?.[activeImageIdx] ?? detailTarget.image_urls?.[0]}
                    alt={detailTarget.name}
                    className="h-full w-full object-cover"
                  />
                </div>
                {(detailTarget.image_urls?.length ?? 0) > 1 && (
                  <div className="flex gap-2 overflow-x-auto">
                    {detailTarget.image_urls!.map((url, idx) => (
                      <button
                        key={url + idx}
                        type="button"
                        onClick={() => setActiveImageIdx(idx)}
                        className={`h-14 w-16 shrink-0 overflow-hidden rounded-lg border ${
                          idx === activeImageIdx ? "border-purple-400" : "border-white/10 opacity-70"
                        }`}
                      >
                        <ProductImage src={url} alt={`${detailTarget.name} ${idx + 1}`} className="h-full w-full object-cover" />
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* Pricing & Supplier */}
              <div className="space-y-4">
                <div>
                  <div className="text-2xl font-extrabold text-white">
                    {formatMoney(detailTarget.price, detailTarget.currency)}{" "}
                    <span className="text-sm font-normal text-zinc-400">/ {detailTarget.unit}</span>
                  </div>
                  <div className="text-xs text-zinc-400">
                    {detailTarget.tax_rate != null ? `Excluding ${detailTarget.tax_rate}% GST` : "Taxes extra as applicable"}
                    {detailTarget.is_demo ? " · Illustrative demo pricing" : ""}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 rounded-xl border border-white/[0.08] bg-[#0B0A10] p-3 text-xs">
                  <div>
                    <span className="text-zinc-500">Availability</span>
                    <div className="font-semibold text-white">
                      {Number(detailTarget.available_quantity) > 0
                        ? `${detailTarget.available_quantity} ${detailTarget.unit}`
                        : "Out of stock"}
                    </div>
                  </div>
                  <div>
                    <span className="text-zinc-500">Min. Order Qty</span>
                    <div className="font-semibold text-white">
                      {detailTarget.minimum_order_quantity ?? 1} {detailTarget.unit}
                    </div>
                  </div>
                  <div>
                    <span className="text-zinc-500">Est. Delivery</span>
                    <div className="font-semibold text-white">
                      {detailTarget.lead_time_days ?? 5} business days
                    </div>
                  </div>
                  <div>
                    <span className="text-zinc-500">Purchase Method</span>
                    <div className="font-semibold capitalize text-white">
                      {detailTarget.purchase_method.replace(/_/g, " ")}
                    </div>
                  </div>
                </div>

                <div className="rounded-xl border border-white/[0.08] bg-[#0B0A10] p-3 text-xs space-y-1">
                  <div className="font-semibold text-purple-300">{detailTarget.seller_name}</div>
                  {detailTarget.seller_location && (
                    <div className="text-zinc-400">Location: {detailTarget.seller_location}</div>
                  )}
                  {detailTarget.brand && <div className="text-zinc-400">Brand: {detailTarget.brand}</div>}
                  {detailTarget.seller_gstin && (
                    <div className="text-zinc-500">
                      GSTIN: {detailTarget.seller_gstin}
                      {detailTarget.is_demo ? " (fictional demo ID)" : ""}
                    </div>
                  )}
                  {detailTarget.delivery_locations && detailTarget.delivery_locations.length > 0 && (
                    <div className="text-zinc-400">
                      Ships to: {detailTarget.delivery_locations.join(", ")}
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  {(detailTarget.purchase_method === "direct_purchase" ||
                    detailTarget.purchase_method === "both") && (
                    <Button
                      className="flex-1"
                      disabled={Number(detailTarget.available_quantity) <= 0 || addCartMut.isPending}
                      onClick={() => {
                        addCartMut.mutate({
                          productId: detailTarget.id,
                          qty: Math.max(1, Number(detailTarget.minimum_order_quantity ?? 1)),
                        });
                        setDetailTarget(null);
                      }}
                    >
                      <ShoppingCart className="h-4 w-4" /> Add to Cart
                    </Button>
                  )}
                  {(detailTarget.purchase_method === "rfq" || detailTarget.purchase_method === "both") && (
                    <Button
                      variant="outline"
                      className="flex-1"
                      onClick={() => {
                        setRfqTarget(detailTarget);
                        setRfqQty(String(Math.max(1, Number(detailTarget.minimum_order_quantity ?? 1))));
                        setDetailTarget(null);
                      }}
                    >
                      <FileSpreadsheet className="h-4 w-4" /> Request Quote
                    </Button>
                  )}
                </div>
              </div>
            </div>

            <p className="mt-4 text-sm leading-relaxed text-zinc-300">{detailTarget.description}</p>

            {detailTarget.specifications && Object.keys(detailTarget.specifications).length > 0 && (
              <div className="mt-5">
                <h3 className="mb-2 text-sm font-semibold text-white">Technical Specifications</h3>
                <div className="overflow-hidden rounded-xl border border-white/[0.08]">
                  <table className="w-full text-left text-xs">
                    <tbody className="divide-y divide-white/[0.06]">
                      {Object.entries(detailTarget.specifications).map(([k, v]) => (
                        <tr key={k} className="bg-[#0B0A10]/60">
                          <td className="w-1/3 px-3 py-2 font-medium capitalize text-zinc-400">
                            {k.replace(/_/g, " ")}
                          </td>
                          <td className="px-3 py-2 text-zinc-100">{String(v)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {relatedProducts.length > 0 && (
              <div className="mt-6">
                <h3 className="mb-2 text-sm font-semibold text-white">Related Products</h3>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  {relatedProducts.map((rp) => (
                    <button
                      key={rp.id}
                      type="button"
                      onClick={() => setDetailTarget(rp)}
                      className="rounded-xl border border-white/[0.08] bg-[#0B0A10] p-2.5 text-left transition-colors hover:border-purple-400/50"
                    >
                      <div className="mb-2 h-20 w-full overflow-hidden rounded-lg bg-[#101014]">
                        <ProductImage src={rp.image_urls?.[0]} alt={rp.name} className="h-full w-full object-cover" />
                      </div>
                      <div className="line-clamp-1 text-xs font-semibold text-white">{rp.name}</div>
                      <div className="text-[11px] text-purple-300">{formatMoney(rp.price, rp.currency)} / {rp.unit}</div>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* RFQ Modal */}
      {rfqTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-white/15 bg-[#101014] p-6 text-white shadow-2xl">
            <h2 className="text-lg font-bold text-white">Request Quotation: {rfqTarget.name}</h2>
            <p className="text-xs text-zinc-400">Seller: {rfqTarget.seller_name}</p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-zinc-300">Required Quantity ({rfqTarget.unit}) *</label>
                <input
                  type="number"
                  min="1"
                  value={rfqQty}
                  onChange={(e) => setRfqQty(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-white/10 bg-[#0B0A10] p-2.5 text-sm text-white"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-zinc-300">Technical Specifications / Delivery Notes</label>
                <textarea
                  rows={3}
                  value={rfqSpecs}
                  onChange={(e) => setRfqSpecs(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-white/10 bg-[#0B0A10] p-2.5 text-sm text-white"
                />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setRfqTarget(null)}>
                Cancel
              </Button>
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
