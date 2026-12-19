import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Loader2, Trash2, UserPlus } from "lucide-react";
import { apiClient } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const ALL_ROLES = [
  "owner",
  "admin",
  "procurement_manager",
  "sales_manager",
  "operations_manager",
  "production_manager",
  "warehouse_manager",
  "logistics_manager",
  "finance_manager",
  "accounts_manager",
  "employee",
  "viewer",
];

export function TeamRolesPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const isAdmin = activeOrganization?.role === "owner" || activeOrganization?.role === "admin";
  const queryClient = useQueryClient();

  const [email, setEmail] = useState("");
  const [role, setRole] = useState("employee");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const teamQuery = useQuery({
    queryKey: ["org-team", orgId],
    queryFn: () => apiClient.getOrgTeam(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ["org-team", orgId] });

  const inviteMutation = useMutation({
    mutationFn: () => apiClient.inviteTeamMember(token, { email: email.trim(), role }, orgId),
    onSuccess: () => {
      invalidate();
      setEmail("");
      setBanner({ type: "success", text: "Invitation recorded." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const roleMutation = useMutation({
    mutationFn: ({ memberId, newRole }: { memberId: string; newRole: string }) =>
      apiClient.updateMemberRole(token, memberId, newRole, orgId),
    onSuccess: () => {
      invalidate();
      setBanner({ type: "success", text: "Member role updated." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const removeMutation = useMutation({
    mutationFn: (memberId: string) => apiClient.removeMember(token, memberId, orgId),
    onSuccess: () => {
      invalidate();
      setBanner({ type: "success", text: "Member removed." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  function handleInvite(e: FormEvent) {
    e.preventDefault();
    setBanner(null);
    inviteMutation.mutate();
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-navy-900">Team &amp; Roles</h2>
        <p className="text-sm text-slate-500">
          Manage organization members, invitations, and role-based permissions.
        </p>
      </div>

      {banner && (
        <div
          className={`flex items-center gap-2 rounded-md border p-3 text-xs ${
            banner.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-red-200 bg-red-50 text-red-800"
          }`}
        >
          {banner.type === "success" ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
          <span>{banner.text}</span>
        </div>
      )}

      {isAdmin && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Invite Team Member</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleInvite} className="flex flex-col gap-3 sm:flex-row">
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="colleague@company.com"
                className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={role}
                onChange={(e) => setRole(e.target.value)}
                className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm capitalize"
              >
                {ALL_ROLES.filter((r) => r !== "owner").map((r) => (
                  <option key={r} value={r}>
                    {r.replace(/_/g, " ")}
                  </option>
                ))}
              </select>
              <Button type="submit" disabled={inviteMutation.isPending}>
                <UserPlus className="h-4 w-4" />
                Invite
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Active Members</CardTitle>
          <CardDescription>Verified members belonging to your organization.</CardDescription>
        </CardHeader>
        <CardContent>
          {teamQuery.isLoading ? (
            <div className="flex items-center justify-center py-8 text-xs text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
              Loading team...
            </div>
          ) : (
            <div className="space-y-2">
              {(teamQuery.data?.members ?? []).map((m) => (
                <div
                  key={m.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 p-3 text-xs"
                >
                  <div className="font-mono text-navy-900">{m.user_id}</div>
                  <div className="flex items-center gap-2">
                    {isAdmin ? (
                      <select
                        value={m.role}
                        onChange={(e) =>
                          roleMutation.mutate({ memberId: m.id, newRole: e.target.value })
                        }
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs capitalize"
                      >
                        {ALL_ROLES.map((r) => (
                          <option key={r} value={r}>
                            {r.replace(/_/g, " ")}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <Badge variant="navy">{m.role.replace(/_/g, " ")}</Badge>
                    )}
                    {isAdmin && (
                      <Button
                        variant="ghost"
                        size="icon"
                        className="text-red-600"
                        onClick={() => removeMutation.mutate(m.id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {(teamQuery.data?.invitations ?? []).length > 0 && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Pending Invitations</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(teamQuery.data?.invitations ?? []).map((inv) => (
              <div
                key={inv.id}
                className="flex items-center justify-between rounded border border-slate-200 bg-slate-50 px-3 py-2"
              >
                <span>{inv.email}</span>
                <div className="flex items-center gap-2">
                  <Badge variant="default">{inv.role.replace(/_/g, " ")}</Badge>
                  <Badge variant="warning">{inv.status}</Badge>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
