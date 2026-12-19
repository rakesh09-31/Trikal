import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Bot,
  Box,
  Briefcase,
  Building2,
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
  Settings,
  ShieldCheck,
  ShoppingCart,
  Truck,
  Users,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

const navGroups = [
  {
    label: "Social",
    items: [
      { label: "Home Feed", to: "/", icon: Home },
      { label: "Marketplace", to: "/marketplace", icon: Package },
      { label: "Cart", to: "/cart", icon: ShoppingCart },
      { label: "Discover", to: "/discover", icon: Compass },
      { label: "Industry Network", to: "/network", icon: Globe },
      { label: "Products", to: "/products", icon: Package },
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
    label: "Evidence",
    items: [
      { label: "Documents", to: "/documents", icon: FileText },
      { label: "Evidence Graph", to: "/evidence-graph", icon: Network },
      { label: "Traceability", to: "/traceability", icon: GitBranch },
    ],
  },
  {
    label: "Collaboration",
    items: [
      { label: "Messages", to: "/messages", icon: MessageSquare },
      { label: "Tasks", to: "/tasks", icon: ClipboardList },
      { label: "Approvals", to: "/approvals", icon: ShieldCheck },
      { label: "AI Assistant", to: "/ai-assistant", icon: Bot },
      { label: "Analytics", to: "/analytics", icon: LayoutDashboard },
    ],
  },
  {
    label: "Administration",
    items: [
      { label: "Business Profile", to: "/organization/profile", icon: Settings },
      { label: "Team & Roles", to: "/organization/team", icon: Users },
    ],
  },
];

const mobileBottomItems = [
  { label: "Home", to: "/", icon: Home },
  { label: "Discover", to: "/discover", icon: Compass },
  { label: "Network", to: "/network", icon: Globe },
  { label: "Orders", to: "/chains", icon: GitBranch },
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
];

export function AppShell() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { user, activeOrganization, signOut } = useAuth();
  const navigate = useNavigate();

  async function handleSignOut() {
    await signOut();
    navigate("/login", { replace: true });
  }

  const sidebarContent = (
    <div className="flex h-full flex-col border-r border-slate-200 bg-white text-navy-900">
      <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5">
        <div className="flex items-center gap-2.5">
          <div className="bg-ig-gradient flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-sm">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-extrabold tracking-wide text-navy-900">TRACEX AI</div>
            <div className="text-[10px] font-medium text-slate-400">Industrial Network</div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileMenuOpen(false)}
          className="rounded-md p-1 text-slate-400 hover:bg-slate-100 lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-4 overflow-y-auto px-3 py-4">
        {navGroups.map((group) => (
          <div key={group.label} className="space-y-0.5">
            <div className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              {group.label}
            </div>
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition-colors",
                      isActive
                        ? "bg-navy-900 text-white shadow-sm"
                        : "text-slate-700 hover:bg-slate-100"
                    )
                  }
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </NavLink>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="space-y-2.5 border-t border-slate-100 p-4">
        <div className="rounded-xl bg-[#F7F8FA] p-3 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate font-semibold text-navy-900">
              {activeOrganization?.organization_name ?? "Workspace"}
            </span>
            {activeOrganization?.role && (
              <Badge variant="success" className="uppercase text-[10px]">
                {activeOrganization.role.replace(/_/g, " ")}
              </Badge>
            )}
          </div>
          <p className="mt-1 truncate text-[11px] text-slate-500">{user?.email ?? ""}</p>
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={() => void handleSignOut()}
          className="w-full justify-start text-slate-600 hover:bg-red-50 hover:text-red-700"
        >
          <LogOut className="h-4 w-4" />
          Sign Out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F7F8FA]">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 lg:block">
        {sidebarContent}
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-navy-950/60 backdrop-blur-sm"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 h-full w-64 shrink-0">{sidebarContent}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur lg:hidden">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            className="rounded-md p-2 text-slate-700 hover:bg-slate-100"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-extrabold tracking-wide text-navy-900">TRACEX AI</span>
          <div className="w-9" />
        </header>

        <main className="flex-1 p-4 pb-20 sm:p-6 lg:p-8 lg:pb-8">
          <Outlet />
        </main>

        {/* Mobile Bottom Navigation */}
        <nav className="fixed bottom-0 left-0 right-0 z-30 flex h-16 items-center justify-around border-t border-slate-200 bg-white lg:hidden">
          {mobileBottomItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex flex-col items-center gap-0.5 px-2 py-1 text-[10px] font-medium",
                    isActive ? "text-navy-900" : "text-slate-400"
                  )
                }
              >
                <Icon className="h-5 w-5" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
