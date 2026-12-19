import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Bell,
  Bot,
  Box,
  Briefcase,
  Building2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Compass,
  Factory,
  FileSpreadsheet,
  FileText,
  GitBranch,
  Globe,
  Home,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Network,
  Package,
  Scale,
  Search,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  Truck,
  Users,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MOTION_EASE } from "@/lib/theme";

const navGroups = [
  {
    label: "Marketplace & Network",
    items: [
      { label: "Home Feed", to: "/", icon: Home },
      { label: "Marketplace", to: "/marketplace", icon: Package },
      { label: "Cart", to: "/cart", icon: ShoppingCart },
      { label: "Discover", to: "/discover", icon: Compass },
      { label: "Industry Network", to: "/network", icon: Globe },
      { label: "My Products", to: "/products", icon: Package },
      { label: "Services", to: "/services", icon: Briefcase },
    ],
  },
  {
    label: "Commerce & Operations",
    items: [
      { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
      { label: "Buyers", to: "/counterparties", icon: Building2 },
      { label: "Requirements", to: "/requirements", icon: ClipboardList },
      { label: "RFQs & Quotes", to: "/rfqs", icon: FileSpreadsheet },
      { label: "Orders", to: "/orders", icon: ShoppingCart },
      { label: "Production", to: "/production", icon: Factory },
      { label: "Logistics", to: "/logistics", icon: Truck },
      { label: "Quality", to: "/quality", icon: ShieldCheck },
      { label: "Finance", to: "/finance", icon: IndianRupee },
      { label: "Transactions", to: "/chains", icon: GitBranch },
      { label: "Inventory", to: "/inventory", icon: Box },
      { label: "Receivables", to: "/receivables", icon: IndianRupee },
      { label: "Reconciliation", to: "/reconciliation", icon: Scale },
    ],
  },
  {
    label: "Evidence & Intelligence",
    items: [
      { label: "Documents", to: "/documents", icon: FileText },
      { label: "Evidence Graph", to: "/evidence-graph", icon: Network },
      { label: "Traceability", to: "/traceability", icon: GitBranch },
      { label: "AI Assistant", to: "/ai-assistant", icon: Bot },
      { label: "Analytics", to: "/analytics", icon: LayoutDashboard },
    ],
  },
  {
    label: "Collaboration",
    items: [
      { label: "Messages", to: "/messages", icon: MessageSquare },
      { label: "Tasks", to: "/tasks", icon: ClipboardList },
      { label: "Approvals", to: "/approvals", icon: ShieldCheck },
    ],
  },
  {
    label: "Administration",
    items: [
      { label: "Business Profile", to: "/organization/profile", icon: Settings },
      { label: "Team & Roles", to: "/organization/team", icon: Users },
      { label: "Admin Marketplace", to: "/admin/marketplace", icon: ShieldCheck, adminOnly: true },
    ],
  },
];

const mobileBottomItems = [
  { label: "Home", to: "/dashboard", icon: LayoutDashboard },
  { label: "Market", to: "/marketplace", icon: Package },
  { label: "Cart", to: "/cart", icon: ShoppingCart },
  { label: "Orders", to: "/orders", icon: ClipboardList },
  { label: "AI", to: "/ai-assistant", icon: Sparkles },
];

export function AppShell() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [quickSearch, setQuickSearch] = useState("");
  const { user, profile, activeOrganization, signOut } = useAuth();
  const isPlatformAdmin = Boolean(profile?.user?.is_platform_admin);
  const navigate = useNavigate();
  const location = useLocation();
  const reduced = useReducedMotion();

  async function handleSignOut() {
    await signOut();
    navigate("/login", { replace: true });
  }

  function handleQuickSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!quickSearch.trim()) return;
    navigate(`/marketplace?q=${encodeURIComponent(quickSearch.trim())}`);
  }

  const sidebarContent = (isMobile = false) => (
    <div className="flex h-full flex-col border-r border-white/[0.09] bg-[#0B0A10]/95 text-white backdrop-blur-xl">
      <div className="flex h-16 items-center justify-between border-b border-white/[0.08] px-4">
        <Link to="/dashboard" className="flex items-center gap-2.5 overflow-hidden">
          <div className="bg-tracex-gradient flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-white shadow-[0_0_20px_-4px_rgba(168,85,247,0.75)]">
            <ShieldCheck className="h-5 w-5" />
          </div>
          {(!collapsed || isMobile) && (
            <div className="truncate">
              <div className="text-sm font-extrabold tracking-wide text-white">
                TRACEX <span className="text-tracex-gradient">AI</span>
              </div>
              <div className="text-[10px] font-medium text-zinc-400">Industrial B2B</div>
            </div>
          )}
        </Link>

        {!isMobile ? (
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="hidden rounded-lg p-1.5 text-zinc-400 hover:bg-white/[0.06] hover:text-white lg:inline-flex"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-white/[0.06] lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        )}
      </div>

      <nav className="no-scrollbar flex-1 space-y-4 overflow-y-auto px-3 py-4">
        {navGroups.map((group) => (
          <div key={group.label} className="space-y-0.5">
            {(!collapsed || isMobile) && (
              <div className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-zinc-500">
                {group.label}
              </div>
            )}
            {group.items
              .filter((item) => !("adminOnly" in item && item.adminOnly) || isPlatformAdmin)
              .map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setMobileMenuOpen(false)}
                    title={collapsed && !isMobile ? item.label : undefined}
                    className={({ isActive }) =>
                      cn(
                        "group relative flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition-all duration-150",
                        isActive
                          ? "bg-tracex-gradient text-white shadow-[0_0_22px_-6px_rgba(168,85,247,0.75)]"
                          : "text-zinc-400 hover:bg-[#17131F] hover:text-white"
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
                  </NavLink>
                );
              })}
          </div>
        ))}
      </nav>

      <div className="space-y-2.5 border-t border-white/[0.08] p-3">
        {(!collapsed || isMobile) && (
          <div className="rounded-xl border border-white/[0.08] bg-[#101014] p-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate font-semibold text-white">
                {activeOrganization?.organization_name ?? "Workspace"}
              </span>
              {activeOrganization?.role && (
                <Badge variant="navy" className="shrink-0 uppercase text-[10px]">
                  {activeOrganization.role.replace(/_/g, " ")}
                </Badge>
              )}
            </div>
            <p className="mt-1 truncate text-[11px] text-zinc-400">{user?.email ?? ""}</p>
          </div>
        )}

        <Button
          variant="ghost"
          size="sm"
          onClick={() => void handleSignOut()}
          className="w-full justify-start text-zinc-400 hover:bg-rose-500/10 hover:text-rose-300"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {(!collapsed || isMobile) && <span>Sign Out</span>}
        </Button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#050505] text-white">
      <motion.aside
        animate={{ width: collapsed ? 76 : 264 }}
        transition={{ duration: 0.22, ease: MOTION_EASE }}
        className="sticky top-0 hidden h-screen shrink-0 lg:block"
      >
        {sidebarContent(false)}
      </motion.aside>

      <AnimatePresence>
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/75 backdrop-blur-sm"
              onClick={() => setMobileMenuOpen(false)}
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ duration: 0.22, ease: MOTION_EASE }}
              className="relative z-10 h-full w-68 shrink-0"
            >
              {sidebarContent(true)}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Global Top Command Header */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-white/[0.08] bg-[#0B0A10]/85 px-4 backdrop-blur-xl sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-lg p-2 text-zinc-300 hover:bg-white/[0.06] lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <form onSubmit={handleQuickSearch} className="relative hidden sm:block sm:w-72 md:w-96">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
              <input
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder="Search industrial products, SKUs, suppliers..."
                className="w-full rounded-xl border border-white/[0.09] bg-[#101014] py-2 pl-9 pr-3 text-xs text-white placeholder:text-zinc-500 focus:border-purple-500/60 focus:outline-none"
              />
            </form>
          </div>

          <div className="flex items-center gap-2">
            <Link to="/ai-assistant">
              <Button
                size="sm"
                className="h-8 rounded-xl bg-tracex-gradient px-3 text-xs font-semibold text-white shadow-[0_0_20px_-5px_rgba(217,70,239,0.75)]"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">TRACEX AI</span>
              </Button>
            </Link>
            <Link
              to="/notifications"
              className="rounded-xl border border-white/[0.08] bg-[#101014] p-2 text-zinc-300 hover:border-purple-400/40 hover:text-white"
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
            </Link>
            <Link
              to="/messages"
              className="rounded-xl border border-white/[0.08] bg-[#101014] p-2 text-zinc-300 hover:border-purple-400/40 hover:text-white"
              title="Messages"
            >
              <MessageSquare className="h-4 w-4" />
            </Link>
            <Link
              to="/organization/profile"
              className="hidden items-center gap-2 rounded-xl border border-white/[0.08] bg-[#101014] px-3 py-1.5 text-xs font-medium text-zinc-200 hover:border-purple-400/40 md:flex"
            >
              <Building2 className="h-3.5 w-3.5 text-purple-400" />
              <span className="max-w-[140px] truncate">{activeOrganization?.organization_name ?? "Workspace"}</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 pb-24 sm:p-6 lg:p-8 lg:pb-10">
          <motion.div
            key={location.pathname}
            initial={reduced ? undefined : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.24, ease: MOTION_EASE }}
          >
            <Outlet />
          </motion.div>
        </main>

        {/* Mobile Bottom Navigation */}
        <nav className="fixed bottom-0 left-0 right-0 z-30 flex h-16 items-center justify-around border-t border-white/[0.09] bg-[#0B0A10]/95 backdrop-blur-xl lg:hidden">
          {mobileBottomItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    "flex flex-col items-center gap-1 px-2 py-1 text-[10px] font-medium transition-colors",
                    isActive ? "text-purple-400" : "text-zinc-500"
                  )
                }
              >
                <Icon className="h-5 w-5" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
