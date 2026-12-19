import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  FileText,
  GitBranch,
  Loader2,
  RefreshCw,
  Server,
} from "lucide-react";
import { apiClient, type HealthResponse } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function DashboardPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const summaryQuery = useQuery({
    queryKey: ["dashboard-summary", orgId],
    queryFn: () => apiClient.getDashboardSummary(token, orgId),
    enabled: Boolean(token && orgId),
    retry: false,
  });

  const healthQuery = useQuery<HealthResponse, Error>({
    queryKey: ["backend-health"],
    queryFn: () => apiClient.getHealth(),
    retry: false,
    refetchOnWindowFocus: false,
  });

  const isConnected = Boolean(healthQuery.data?.status === "ok" && !healthQuery.error);
  const summary = summaryQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Dashboard</h2>
          <p className="text-sm text-slate-500">
            Live overview of buyers, transactions, and evidence status.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/counterparties"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-navy-900 hover:bg-slate-50"
          >
            <Building2 className="h-3.5 w-3.5 text-emerald-600" />
            Buyers
          </Link>
          <Link
            to="/chains"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-navy-900 hover:bg-slate-50"
          >
            <GitBranch className="h-3.5 w-3.5 text-emerald-600" />
            Transactions
          </Link>
          <Link
            to="/documents"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-emerald-600 px-3 text-xs font-medium text-white hover:bg-emerald-700"
          >
            <FileText className="h-3.5 w-3.5" />
            Documents
          </Link>
        </div>
      </div>

      {/* Real Database Statistics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Total Buyers</CardDescription>
            <CardTitle className="text-2xl font-bold text-navy-900">
              {summaryQuery.isLoading ? "…" : (summary?.total_buyers ?? "—")}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Total Transactions</CardDescription>
            <CardTitle className="text-2xl font-bold text-navy-900">
              {summaryQuery.isLoading ? "…" : (summary?.total_transactions ?? "—")}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Active</CardDescription>
            <CardTitle className="text-2xl font-bold text-navy-900">
              {summaryQuery.isLoading ? "…" : (summary?.active_transactions ?? "—")}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Completed</CardDescription>
            <CardTitle className="text-2xl font-bold text-emerald-700">
              {summaryQuery.isLoading ? "…" : (summary?.completed_transactions ?? "—")}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="text-xs">Requiring Attention</CardDescription>
            <CardTitle className="text-2xl font-bold text-amber-700">
              {summaryQuery.isLoading ? "…" : (summary?.attention_required_transactions ?? "—")}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      {summaryQuery.error && (
        <div className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          {(summaryQuery.error as Error).message}
        </div>
      )}

      {/* Concise Backend Health Bar */}
      <Card>
        <CardContent className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <Server className="h-4 w-4 text-navy-800" />
            <div className="text-xs">
              <span className="font-semibold text-navy-900">API Service</span>
              <span className="mx-2 text-slate-300">•</span>
              {healthQuery.isLoading || healthQuery.isFetching ? (
                <Badge variant="warning">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  Checking
                </Badge>
              ) : isConnected ? (
                <Badge variant="success">
                  <CheckCircle2 className="h-3 w-3" />
                  Connected
                </Badge>
              ) : (
                <Badge variant="critical">
                  <AlertCircle className="h-3 w-3" />
                  Disconnected
                </Badge>
              )}
              {healthQuery.error && (
                <span className="ml-2 text-red-700">{healthQuery.error.message}</span>
              )}
            </div>
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={() => void healthQuery.refetch()}
            disabled={healthQuery.isFetching}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${healthQuery.isFetching ? "animate-spin" : ""}`} />
            Check Status
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
