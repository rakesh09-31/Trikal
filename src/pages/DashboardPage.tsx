import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  GitBranch,
  Loader2,
  Package,
  RefreshCw,
  Server,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  Store,
} from "lucide-react";
import { apiClient, type HealthResponse } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cardHoverMotion, MOTION_EASE } from "@/lib/theme";

function formatINR(val: number | null | undefined) {
  if (val == null) return "Quote Only";
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(
    Number(val)
  );
}

export function DashboardPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const summaryQ = useQuery({
    queryKey: ["dashboard-summary", orgId],
    queryFn: () => apiClient.getDashboardSummary(token, orgId),
    enabled: Boolean(token && orgId),
    retry: false,
  });

  const myProdsQ = useQuery({
    queryKey: ["dashboard-my-products", orgId],
    queryFn: () => apiClient.listProducts(token, { mine_only: true }, orgId),
    enabled: Boolean(token && orgId),
    retry: false,
  });

  const posQ = useQuery({
    queryKey: ["dashboard-pos", orgId],
    queryFn: () => apiClient.listPurchaseOrders(token, orgId),
    enabled: Boolean(token && orgId),
    retry: false,
  });

  const sosQ = useQuery({
    queryKey: ["dashboard-sos", orgId],
    queryFn: () => apiClient.listSalesOrders(token, orgId),
    enabled: Boolean(token && orgId),
    retry: false,
  });

  const rfqsQ = useQuery({
    queryKey: ["dashboard-rfqs", orgId],
    queryFn: () => apiClient.listRfqs(token, { mine_only: false }, orgId),
    enabled: Boolean(token && orgId),
    retry: false,
  });

  const marketQ = useQuery({
    queryKey: ["dashboard-market-recs", orgId],
    queryFn: () => apiClient.listMarketplaceProducts(token, { sort: "newest" }, orgId),
    enabled: Boolean(token && orgId),
    retry: false,
  });

  const healthQ = useQuery<HealthResponse, Error>({
    queryKey: ["backend-health"],
    queryFn: () => apiClient.getHealth(),
    retry: false,
    refetchOnWindowFocus: false,
  });

  const isConnected = Boolean(healthQ.data?.status === "ok" && !healthQ.error);
  const summary = summaryQ.data;
  const recs = (marketQ.data ?? []).slice(0, 6);

  const metrics = [
    {
      label: "My Products",
      value: myProdsQ.isLoading ? "…" : (myProdsQ.data?.length ?? 0),
      icon: Package,
      accent: "from-purple-500/20 to-fuchsia-500/10 border-purple-500/25",
      to: "/products",
    },
    {
      label: "Purchase Orders",
      value: posQ.isLoading ? "…" : (posQ.data?.length ?? 0),
      icon: ShoppingBag,
      accent: "from-fuchsia-500/20 to-sky-500/10 border-fuchsia-500/25",
      to: "/orders",
    },
    {
      label: "Sales Orders",
      value: sosQ.isLoading ? "…" : (sosQ.data?.length ?? 0),
      icon: Store,
      accent: "from-sky-500/20 to-purple-500/10 border-sky-500/25",
      to: "/orders",
    },
    {
      label: "RFQs & Quotes",
      value: rfqsQ.isLoading ? "…" : (rfqsQ.data?.length ?? 0),
      icon: FileSpreadsheet,
      accent: "from-violet-500/20 to-purple-500/10 border-violet-500/25",
      to: "/rfqs",
    },
    {
      label: "Evidence Chains",
      value: summaryQ.isLoading ? "…" : (summary?.total_transactions ?? 0),
      icon: GitBranch,
      accent: "from-emerald-500/20 to-sky-500/10 border-emerald-500/25",
      to: "/chains",
    },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Welcome Command Banner */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: MOTION_EASE }}
        className="relative overflow-hidden rounded-3xl border border-purple-500/25 bg-gradient-to-br from-[#17131F] via-[#101014] to-[#0B0A10] p-6 sm:p-8"
      >
        <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-purple-600/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-56 w-56 rounded-full bg-[#22B8FF]/10 blur-3xl" />

        <div className="relative z-10 flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2">
            <Badge variant="navy" className="text-[11px]">
              <Sparkles className="h-3 w-3 text-purple-300" />
              Industrial Command Center
            </Badge>
            <h1 className="text-2xl font-extrabold tracking-tight text-white sm:text-3xl">
              Welcome back, <span className="text-tracex-gradient">{activeOrganization?.organization_name ?? "Partner"}</span>
            </h1>
            <p className="max-w-2xl text-sm text-zinc-400">
              Procure industrial materials, manage your product catalog, track orders, and verify transaction evidence in one unified workspace.
            </p>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Link to="/marketplace">
              <Button size="sm">
                <Store className="h-4 w-4" /> Browse Marketplace
              </Button>
            </Link>
            <Link to="/products">
              <Button variant="secondary" size="sm">
                <Package className="h-4 w-4" /> My Products
              </Button>
            </Link>
            <Link to="/cart">
              <Button variant="outline" size="sm">
                <ShoppingCart className="h-4 w-4" /> Cart
              </Button>
            </Link>
            <Link to="/ai-assistant">
              <Button variant="outline" size="sm">
                <Sparkles className="h-4 w-4 text-purple-400" /> AI Assistant
              </Button>
            </Link>
          </div>
        </div>
      </motion.div>

      {/* Live Metric Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {metrics.map((m) => {
          const Icon = m.icon;
          return (
            <motion.div key={m.label} {...cardHoverMotion}>
              <Link to={m.to} className="block">
                <Card className={`bg-gradient-to-br ${m.accent} transition-colors hover:border-purple-400/50`}>
                  <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardDescription className="text-xs font-medium text-zinc-300">{m.label}</CardDescription>
                    <Icon className="h-4 w-4 text-purple-300" />
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-extrabold text-white">{m.value}</div>
                  </CardContent>
                </Card>
              </Link>
            </motion.div>
          );
        })}
      </div>

      {/* Recommended Industrial Products */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-white">Recommended Industrial Products</h2>
            <p className="text-xs text-zinc-400">Live published listings from verified &amp; demo industrial suppliers</p>
          </div>
          <Link to="/marketplace" className="inline-flex items-center gap-1 text-xs font-semibold text-purple-400 hover:text-purple-300">
            View all <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {marketQ.isLoading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-64 animate-pulse rounded-2xl border border-white/[0.08] bg-[#101014]" />
            ))}
          </div>
        ) : recs.length === 0 ? (
          <Card>
            <CardContent className="p-8 text-center text-sm text-zinc-400">
              No marketplace listings available yet. Visit the Marketplace to explore.
            </CardContent>
          </Card>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {recs.map((p) => (
              <motion.div key={p.id} {...cardHoverMotion}>
                <Link to="/marketplace" className="block h-full">
                  <Card className="h-full overflow-hidden border-white/[0.09] transition-colors hover:border-purple-500/40">
                    <div className="relative h-40 w-full overflow-hidden bg-[#0B0A10]">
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
                        <span className="absolute right-2.5 top-2.5 rounded-full border border-purple-400/30 bg-black/70 px-2.5 py-0.5 text-[10px] font-bold text-purple-200 backdrop-blur">
                          DEMO
                        </span>
                      )}
                    </div>
                    <CardContent className="space-y-1.5 p-4">
                      <div className="line-clamp-1 font-bold text-white">{p.name}</div>
                      <div className="text-xs font-medium text-purple-300">{p.seller_name}</div>
                      <div className="flex items-center justify-between pt-1 text-sm">
                        <span className="font-bold text-white">
                          {formatINR(p.price)} <span className="text-xs font-normal text-zinc-400">/ {p.unit}</span>
                        </span>
                        <span className="text-xs text-zinc-400">Stock: {p.available_quantity}</span>
                      </div>
                    </CardContent>
                  </Card>
                </Link>
              </motion.div>
            ))}
          </div>
        )}
      </div>

      {/* Quick Operations + Backend Health */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Quick Actions</CardTitle>
            <CardDescription className="text-xs">Jump directly to core procurement &amp; evidence workflows</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Link to="/counterparties">
              <Button variant="outline" size="sm"><Building2 className="h-3.5 w-3.5 text-purple-400" /> Buyers</Button>
            </Link>
            <Link to="/documents">
              <Button variant="outline" size="sm"><FileText className="h-3.5 w-3.5 text-sky-400" /> Documents</Button>
            </Link>
            <Link to="/chains">
              <Button variant="outline" size="sm"><GitBranch className="h-3.5 w-3.5 text-fuchsia-400" /> Transactions</Button>
            </Link>
            <Link to="/inventory">
              <Button variant="outline" size="sm"><Package className="h-3.5 w-3.5 text-emerald-400" /> Inventory</Button>
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex h-full flex-col justify-between gap-3 py-5 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 bg-[#17131F]">
                <Server className="h-4 w-4 text-purple-400" />
              </div>
              <div className="space-y-1 text-xs">
                <div className="font-semibold text-white">FastAPI &amp; Supabase Status</div>
                {healthQ.isLoading || healthQ.isFetching ? (
                  <Badge variant="warning">
                    <Loader2 className="h-3 w-3 animate-spin" /> Checking
                  </Badge>
                ) : isConnected ? (
                  <Badge variant="success">
                    <CheckCircle2 className="h-3 w-3" /> Live &amp; Connected
                  </Badge>
                ) : (
                  <Badge variant="critical">
                    <AlertCircle className="h-3 w-3" /> Disconnected
                  </Badge>
                )}
              </div>
            </div>
            <Button variant="outline" size="sm" onClick={() => void healthQ.refetch()} disabled={healthQ.isFetching}>
              <RefreshCw className={`h-3.5 w-3.5 ${healthQ.isFetching ? "animate-spin" : ""}`} />
              Check Status
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
