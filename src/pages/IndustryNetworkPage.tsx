import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Check, Loader2, Search, UserPlus, X } from "lucide-react";
import { apiClient } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type TabKey = "discover" | "industries" | "connections";

export function IndustryNetworkPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<TabKey>("discover");
  const [search, setSearch] = useState("");
  const [industry, setIndustry] = useState("");
  const [banner, setBanner] = useState<string | null>(null);

  const industriesQuery = useQuery({
    queryKey: ["network-industries", orgId],
    queryFn: () => apiClient.listIndustries(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const discoverQuery = useQuery({
    queryKey: ["network-businesses", orgId, search, industry],
    queryFn: () =>
      apiClient.discoverBusinesses(
        token,
        { search: search.trim() || undefined, industry: industry || undefined },
        orgId
      ),
    enabled: Boolean(token && orgId),
  });

  const connectionsQuery = useQuery({
    queryKey: ["network-connections", orgId],
    queryFn: () => apiClient.listConnections(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["network-businesses"] });
    void queryClient.invalidateQueries({ queryKey: ["network-connections"] });
  };

  const connectMutation = useMutation({
    mutationFn: (recipientOrgId: string) =>
      apiClient.sendConnection(
        token,
        { recipient_org_id: recipientOrgId, relationship_tag: "partner" },
        orgId
      ),
    onSuccess: () => {
      invalidate();
      setBanner("Connection request sent.");
    },
  });

  const respondMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiClient.updateConnection(token, id, { status }, orgId),
    onSuccess: (_res, vars) => {
      invalidate();
      setBanner(`Connection marked as ${vars.status}.`);
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Industry Network</h2>
          <p className="text-sm text-slate-500">
            Discover verified industries, manufacturers, suppliers, buyers, and logistics partners.
          </p>
        </div>

        <div className="flex gap-1.5">
          {(
            [
              ["discover", "Discover Businesses"],
              ["industries", "Industry Directory"],
              ["connections", "Connections"],
            ] as [TabKey, string][]
          ).map(([k, label]) => (
            <Button
              key={k}
              size="sm"
              variant={tab === k ? "secondary" : "outline"}
              onClick={() => setTab(k)}
            >
              {label}
            </Button>
          ))}
        </div>
      </div>

      {banner && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
          {banner}
        </div>
      )}

      {tab === "discover" && (
        <div className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search companies, products, or services..."
                className="w-full rounded-md border border-slate-300 py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <select
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All industries</option>
              {(industriesQuery.data ?? []).map((ind) => (
                <option key={ind.name} value={ind.name}>
                  {ind.name}
                </option>
              ))}
            </select>
          </div>

          {discoverQuery.isLoading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
              Searching network...
            </div>
          ) : (discoverQuery.data ?? []).length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-slate-500">
                No discoverable businesses match your filters yet.
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {(discoverQuery.data ?? []).map((biz) => (
                <Card key={biz.organization_id}>
                  <CardHeader className="pb-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <CardTitle className="text-sm">{biz.company_name}</CardTitle>
                        <CardDescription className="text-xs">
                          {biz.industry || "General"}
                          {biz.city || biz.state
                            ? ` • ${[biz.city, biz.state].filter(Boolean).join(", ")}`
                            : ""}
                        </CardDescription>
                      </div>
                      <Badge variant={biz.verification_status === "verified" ? "success" : "default"}>
                        {biz.verification_status}
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs text-slate-600">
                    <p className="line-clamp-2">{biz.description || "No description provided."}</p>
                    <div className="flex flex-wrap gap-1">
                      {biz.business_roles.slice(0, 3).map((r) => (
                        <Badge key={r} variant="navy" className="capitalize">
                          {r.replace(/_/g, " ")}
                        </Badge>
                      ))}
                    </div>
                    {biz.connection_status ? (
                      <Badge variant={biz.connection_status === "accepted" ? "success" : "warning"}>
                        {biz.connection_status}
                      </Badge>
                    ) : (
                      <Button
                        size="sm"
                        className="w-full"
                        onClick={() => connectMutation.mutate(biz.organization_id)}
                      >
                        <UserPlus className="h-3.5 w-3.5" />
                        Connect
                      </Button>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "industries" && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(industriesQuery.data ?? []).map((ind) => (
            <button
              type="button"
              key={ind.name}
              onClick={() => {
                setIndustry(ind.name);
                setTab("discover");
              }}
              className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-4 text-left transition-colors hover:border-emerald-500"
            >
              <div className="flex items-center gap-2.5">
                <Building2 className="h-4 w-4 text-emerald-600" />
                <span className="text-sm font-medium text-navy-900">{ind.name}</span>
              </div>
              <Badge variant="default">{ind.business_count}</Badge>
            </button>
          ))}
        </div>
      )}

      {tab === "connections" && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Business Connections</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {(connectionsQuery.data ?? []).length === 0 ? (
              <p className="text-xs text-slate-500">No connections yet.</p>
            ) : (
              (connectionsQuery.data ?? []).map((c) => (
                <div
                  key={c.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-slate-50 p-3 text-xs"
                >
                  <div>
                    <div className="font-semibold text-navy-900">{c.peer_company_name}</div>
                    <div className="text-slate-500">
                      {c.peer_industry || "—"} • {c.relationship_tag.replace(/_/g, " ")} •{" "}
                      {c.direction}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge
                      variant={
                        c.status === "accepted"
                          ? "success"
                          : c.status === "rejected" || c.status === "blocked"
                            ? "critical"
                            : "warning"
                      }
                    >
                      {c.status}
                    </Badge>
                    {c.direction === "incoming" && c.status === "pending" && (
                      <>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => respondMutation.mutate({ id: c.id, status: "accepted" })}
                        >
                          <Check className="h-3.5 w-3.5 text-emerald-600" />
                          Accept
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => respondMutation.mutate({ id: c.id, status: "rejected" })}
                        >
                          <X className="h-3.5 w-3.5 text-red-600" />
                          Reject
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
