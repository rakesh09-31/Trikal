import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Archive,
  Building2,
  CheckCircle2,
  Loader2,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { apiClient, type Counterparty, type CounterpartyPayload } from "@/lib/api";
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

const GSTIN_REGEX = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$/;
const EMAIL_REGEX = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

interface BuyerFormState {
  name: string;
  company_name: string;
  email: string;
  phone: string;
  address: string;
  gstin: string;
}

const emptyForm: BuyerFormState = {
  name: "",
  company_name: "",
  email: "",
  phone: "",
  address: "",
  gstin: "",
};

export function BuyersPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [gstinFilter, setGstinFilter] = useState<"all" | "with" | "without">("all");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [page, setPage] = useState(1);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingBuyer, setEditingBuyer] = useState<Counterparty | null>(null);
  const [form, setForm] = useState<BuyerFormState>(emptyForm);
  const [formError, setFormError] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const hasGstinParam =
    gstinFilter === "with" ? true : gstinFilter === "without" ? false : undefined;

  const { data, isLoading, error } = useQuery({
    queryKey: ["counterparties", orgId, search, gstinFilter, includeArchived, page],
    queryFn: () =>
      apiClient.listCounterparties(
        token,
        {
          search: search.trim() || undefined,
          has_gstin: hasGstinParam,
          include_archived: includeArchived,
          page,
          page_size: 10,
        },
        orgId
      ),
    enabled: Boolean(token && orgId),
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["counterparties"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    void queryClient.invalidateQueries({ queryKey: ["chains"] });
  };

  const saveMutation = useMutation({
    mutationFn: async (payload: CounterpartyPayload) => {
      if (editingBuyer) {
        return apiClient.updateCounterparty(token, editingBuyer.id, payload, orgId);
      }
      return apiClient.createCounterparty(token, payload, orgId);
    },
    onSuccess: () => {
      invalidateAll();
      setModalOpen(false);
      setEditingBuyer(null);
      setForm(emptyForm);
      setFormError(null);
      setBanner({
        type: "success",
        text: editingBuyer ? "Buyer updated successfully." : "Buyer added successfully.",
      });
    },
    onError: (err: Error) => setFormError(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (buyerId: string) => apiClient.deleteCounterparty(token, buyerId, orgId),
    onSuccess: () => {
      invalidateAll();
      setBanner({ type: "success", text: "Buyer deleted." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const archiveMutation = useMutation({
    mutationFn: ({ buyerId, is_archived }: { buyerId: string; is_archived: boolean }) =>
      apiClient.updateCounterparty(token, buyerId, { is_archived }, orgId),
    onSuccess: (_res, vars) => {
      invalidateAll();
      setBanner({
        type: "success",
        text: vars.is_archived ? "Buyer archived." : "Buyer restored.",
      });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  function openCreate() {
    setEditingBuyer(null);
    setForm(emptyForm);
    setFormError(null);
    setBanner(null);
    setModalOpen(true);
  }

  function openEdit(buyer: Counterparty) {
    setEditingBuyer(buyer);
    setForm({
      name: buyer.name,
      company_name: buyer.company_name ?? "",
      email: buyer.email ?? "",
      phone: buyer.phone ?? "",
      address: buyer.address ?? "",
      gstin: buyer.gstin ?? "",
    });
    setFormError(null);
    setBanner(null);
    setModalOpen(true);
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    const trimmedName = form.name.trim();
    if (trimmedName.length < 2) {
      setFormError("Buyer name must be at least 2 characters.");
      return;
    }
    const email = form.email.trim();
    if (email && !EMAIL_REGEX.test(email)) {
      setFormError("Please enter a valid email address.");
      return;
    }
    const gstin = form.gstin.trim().toUpperCase();
    if (gstin && !GSTIN_REGEX.test(gstin)) {
      setFormError("GSTIN must be a valid 15-character Indian GSTIN (or leave blank).");
      return;
    }

    saveMutation.mutate({
      name: trimmedName,
      company_name: form.company_name.trim() || null,
      email: email || null,
      phone: form.phone.trim() || null,
      address: form.address.trim() || null,
      gstin: gstin || null,
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Buyers</h2>
          <p className="text-sm text-slate-500">
            Manage counterparties connected to your transaction evidence chains.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          Add Buyer
        </Button>
      </div>

      {banner && (
        <div
          className={`flex items-center justify-between gap-2 rounded-md border p-3 text-xs ${
            banner.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-red-200 bg-red-50 text-red-800"
          }`}
        >
          <span className="flex items-center gap-2">
            {banner.type === "success" ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            ) : (
              <AlertCircle className="h-4 w-4 text-red-600" />
            )}
            {banner.text}
          </span>
          <button type="button" onClick={() => setBanner(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <Card>
        <CardHeader className="pb-4">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search by buyer name, company, email, or GSTIN..."
                className="w-full rounded-md border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={gstinFilter}
                onChange={(e) => {
                  setGstinFilter(e.target.value as "all" | "with" | "without");
                  setPage(1);
                }}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700"
              >
                <option value="all">All GSTIN statuses</option>
                <option value="with">With GSTIN</option>
                <option value="without">Without GSTIN</option>
              </select>

              <label className="flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeArchived}
                  onChange={(e) => {
                    setIncludeArchived(e.target.checked);
                    setPage(1);
                  }}
                />
                Show archived
              </label>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {isLoading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
              Loading buyers...
            </div>
          ) : error ? (
            <div className="rounded-md border border-red-200 bg-red-50 p-4 text-xs text-red-800">
              {(error as Error).message}
            </div>
          ) : !data || data.items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-300 py-12 text-center">
              <Building2 className="h-8 w-8 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-navy-900">No buyers found</p>
              <p className="mt-1 text-xs text-slate-500">
                Add your first buyer to start creating transaction chains.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="py-3 pr-4">Buyer / Company</th>
                      <th className="py-3 pr-4">Contact</th>
                      <th className="py-3 pr-4">GSTIN</th>
                      <th className="py-3 pr-4">Transactions</th>
                      <th className="py-3 pr-4">Status</th>
                      <th className="py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.items.map((buyer) => (
                      <tr key={buyer.id} className="hover:bg-slate-50/70">
                        <td className="py-3 pr-4">
                          <div className="font-medium text-navy-900">{buyer.name}</div>
                          <div className="text-xs text-slate-500">
                            {buyer.company_name || "—"}
                          </div>
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-600">
                          <div>{buyer.email || "—"}</div>
                          <div>{buyer.phone || "—"}</div>
                        </td>
                        <td className="py-3 pr-4 font-mono text-xs text-slate-700">
                          {buyer.gstin || "—"}
                        </td>
                        <td className="py-3 pr-4 text-xs font-medium text-navy-900">
                          {buyer.transaction_count}
                        </td>
                        <td className="py-3 pr-4">
                          {buyer.is_archived ? (
                            <Badge variant="default">Archived</Badge>
                          ) : (
                            <Badge variant="success">Active</Badge>
                          )}
                        </td>
                        <td className="py-3 text-right">
                          <div className="inline-flex items-center gap-1">
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Edit buyer"
                              onClick={() => openEdit(buyer)}
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              title={buyer.is_archived ? "Restore buyer" : "Archive buyer"}
                              onClick={() =>
                                archiveMutation.mutate({
                                  buyerId: buyer.id,
                                  is_archived: !buyer.is_archived,
                                })
                              }
                            >
                              <Archive className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              title={
                                buyer.transaction_count > 0
                                  ? "Cannot delete buyer with linked transactions"
                                  : "Delete buyer"
                              }
                              disabled={buyer.transaction_count > 0}
                              onClick={() => {
                                if (window.confirm(`Delete buyer "${buyer.name}"?`)) {
                                  deleteMutation.mutate(buyer.id);
                                }
                              }}
                              className="text-red-600 hover:bg-red-50 hover:text-red-700 disabled:text-slate-300"
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {data.total_pages > 1 && (
                <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <span>
                    Page {data.page} of {data.total_pages} ({data.total} total)
                  </span>
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => p - 1)}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page >= data.total_pages}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-lg shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>{editingBuyer ? "Edit Buyer" : "Add Buyer"}</CardTitle>
                <CardDescription>
                  GSTIN is optional. Email and GSTIN formats are validated.
                </CardDescription>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setModalOpen(false)}
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </Button>
            </CardHeader>
            <CardContent>
              {formError && (
                <div className="mb-4 flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                  <span>{formError}</span>
                </div>
              )}
              <form onSubmit={handleSubmit} className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Buyer Name *
                    </label>
                    <input
                      required
                      value={form.name}
                      onChange={(e) => setForm({ ...form, name: e.target.value })}
                      className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Company Name
                    </label>
                    <input
                      value={form.company_name}
                      onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                      className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Email</label>
                    <input
                      type="email"
                      value={form.email}
                      onChange={(e) => setForm({ ...form, email: e.target.value })}
                      className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Phone</label>
                    <input
                      value={form.phone}
                      onChange={(e) => setForm({ ...form, phone: e.target.value })}
                      className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    GSTIN (Optional)
                  </label>
                  <input
                    maxLength={15}
                    value={form.gstin}
                    onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })}
                    placeholder="27AABCU9603R1ZM"
                    className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Business Address
                  </label>
                  <textarea
                    rows={2}
                    value={form.address}
                    onChange={(e) => setForm({ ...form, address: e.target.value })}
                    className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" disabled={saveMutation.isPending}>
                    {saveMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                    {editingBuyer ? "Save Changes" : "Add Buyer"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
