import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Archive,
  CheckCircle2,
  Eye,
  GitBranch,
  Loader2,
  Pencil,
  Plus,
  Search,
  X,
} from "lucide-react";
import {
  apiClient,
  type ChainStatus,
  type TransactionChain,
} from "@/lib/api";
import {
  CHAIN_STATUS_OPTIONS,
  chainStatusVariant,
  formatChainStatus,
  formatCurrency,
  formatDate,
} from "@/lib/format";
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

interface ChainFormState {
  counterparty_id: string;
  title: string;
  description: string;
  transaction_date: string;
  expected_amount: string;
  currency: string;
  status: ChainStatus;
}

const todayIso = () => new Date().toISOString().slice(0, 10);

const emptyChainForm = (): ChainFormState => ({
  counterparty_id: "",
  title: "",
  description: "",
  transaction_date: todayIso(),
  expected_amount: "",
  currency: "INR",
  status: "draft",
});

export function TransactionsPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ChainStatus | "">("");
  const [buyerFilter, setBuyerFilter] = useState("");
  const [sortBy, setSortBy] = useState<"created_at" | "transaction_date">("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingChain, setEditingChain] = useState<TransactionChain | null>(null);
  const [form, setForm] = useState<ChainFormState>(emptyChainForm);
  const [formError, setFormError] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const buyersQuery = useQuery({
    queryKey: ["counterparties-options", orgId],
    queryFn: () =>
      apiClient.listCounterparties(token, { include_archived: false, page: 1, page_size: 100 }, orgId),
    enabled: Boolean(token && orgId),
  });

  const chainsQuery = useQuery({
    queryKey: ["chains", orgId, search, statusFilter, buyerFilter, sortBy, sortDir, page],
    queryFn: () =>
      apiClient.listChains(
        token,
        {
          search: search.trim() || undefined,
          status: statusFilter || undefined,
          counterparty_id: buyerFilter || undefined,
          include_archived: statusFilter === "archived",
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          page_size: 10,
        },
        orgId
      ),
    enabled: Boolean(token && orgId),
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["chains"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    void queryClient.invalidateQueries({ queryKey: ["counterparties"] });
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      const amountVal = form.expected_amount.trim()
        ? Number(form.expected_amount)
        : null;
      if (editingChain) {
        return apiClient.updateChain(
          token,
          editingChain.id,
          {
            counterparty_id: form.counterparty_id,
            title: form.title.trim(),
            description: form.description.trim() || null,
            transaction_date: form.transaction_date,
            expected_amount: amountVal,
            currency: form.currency.trim().toUpperCase() || "INR",
            status: form.status,
          },
          orgId
        );
      }
      return apiClient.createChain(
        token,
        {
          counterparty_id: form.counterparty_id,
          title: form.title.trim(),
          description: form.description.trim() || null,
          transaction_date: form.transaction_date,
          expected_amount: amountVal,
          currency: form.currency.trim().toUpperCase() || "INR",
          status: form.status,
        },
        orgId
      );
    },
    onSuccess: (result) => {
      invalidateAll();
      setModalOpen(false);
      setEditingChain(null);
      setForm(emptyChainForm());
      setFormError(null);
      setBanner({
        type: "success",
        text: editingChain
          ? `Transaction ${result.chain_code} updated.`
          : `Transaction ${result.chain_code} created.`,
      });
    },
    onError: (err: Error) => setFormError(err.message),
  });

  const archiveMutation = useMutation({
    mutationFn: (chainId: string) => apiClient.archiveChain(token, chainId, orgId),
    onSuccess: (result) => {
      invalidateAll();
      setBanner({ type: "success", text: `Transaction ${result.chain_code} archived.` });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  function openCreate() {
    setEditingChain(null);
    setForm(emptyChainForm());
    setFormError(null);
    setBanner(null);
    setModalOpen(true);
  }

  function openEdit(chain: TransactionChain) {
    setEditingChain(chain);
    setForm({
      counterparty_id: chain.counterparty_id ?? "",
      title: chain.title,
      description: chain.description ?? "",
      transaction_date: chain.transaction_date ?? todayIso(),
      expected_amount: chain.expected_amount !== null ? String(chain.expected_amount) : "",
      currency: chain.currency || "INR",
      status: chain.status,
    });
    setFormError(null);
    setBanner(null);
    setModalOpen(true);
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    if (!form.counterparty_id) {
      setFormError("Please select a valid buyer.");
      return;
    }
    if (form.title.trim().length < 2) {
      setFormError("Transaction title must be at least 2 characters.");
      return;
    }
    if (form.expected_amount.trim() && (Number.isNaN(Number(form.expected_amount)) || Number(form.expected_amount) < 0)) {
      setFormError("Expected amount must be a non-negative number.");
      return;
    }
    saveMutation.mutate();
  }

  const buyers = buyersQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Transactions</h2>
          <p className="text-sm text-slate-500">
            Track buyer transactions with atomic, organization-unique TR codes.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          Create Transaction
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
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search by code (TR-0001), title, or buyer..."
                className="w-full rounded-md border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value as ChainStatus | "");
                  setPage(1);
                }}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700"
              >
                <option value="">All active statuses</option>
                {CHAIN_STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              <select
                value={buyerFilter}
                onChange={(e) => {
                  setBuyerFilter(e.target.value);
                  setPage(1);
                }}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700"
              >
                <option value="">All buyers</option>
                {buyers.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                    {b.company_name ? ` (${b.company_name})` : ""}
                  </option>
                ))}
              </select>

              <select
                value={`${sortBy}:${sortDir}`}
                onChange={(e) => {
                  const [sb, sd] = e.target.value.split(":") as [
                    "created_at" | "transaction_date",
                    "asc" | "desc",
                  ];
                  setSortBy(sb);
                  setSortDir(sd);
                }}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700"
              >
                <option value="created_at:desc">Newest created</option>
                <option value="created_at:asc">Oldest created</option>
                <option value="transaction_date:desc">Latest date</option>
                <option value="transaction_date:asc">Earliest date</option>
              </select>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {chainsQuery.isLoading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
              Loading transactions...
            </div>
          ) : chainsQuery.error ? (
            <div className="rounded-md border border-red-200 bg-red-50 p-4 text-xs text-red-800">
              {(chainsQuery.error as Error).message}
            </div>
          ) : !chainsQuery.data || chainsQuery.data.items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-300 py-12 text-center">
              <GitBranch className="h-8 w-8 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-navy-900">No transactions found</p>
              <p className="mt-1 text-xs text-slate-500">
                Create a transaction for an existing buyer to start tracking evidence.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="py-3 pr-4">Code</th>
                      <th className="py-3 pr-4">Title</th>
                      <th className="py-3 pr-4">Buyer</th>
                      <th className="py-3 pr-4">Date</th>
                      <th className="py-3 pr-4">Expected Amount</th>
                      <th className="py-3 pr-4">Status</th>
                      <th className="py-3 pr-4">Updated</th>
                      <th className="py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {chainsQuery.data.items.map((chain) => (
                      <tr key={chain.id} className="hover:bg-slate-50/70">
                        <td className="py-3 pr-4 font-mono text-xs font-semibold text-navy-900">
                          {chain.chain_code}
                        </td>
                        <td className="py-3 pr-4 font-medium text-navy-900">{chain.title}</td>
                        <td className="py-3 pr-4 text-xs text-slate-600">
                          <div>{chain.buyer?.name ?? "—"}</div>
                          <div className="text-slate-400">
                            {chain.buyer?.company_name ?? ""}
                          </div>
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-600">
                          {formatDate(chain.transaction_date)}
                        </td>
                        <td className="py-3 pr-4 text-xs font-medium text-navy-900">
                          {formatCurrency(chain.expected_amount, chain.currency)}
                        </td>
                        <td className="py-3 pr-4">
                          <Badge variant={chainStatusVariant(chain.status)}>
                            {formatChainStatus(chain.status)}
                          </Badge>
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-500">
                          {formatDate(chain.updated_at)}
                        </td>
                        <td className="py-3 text-right">
                          <div className="inline-flex items-center gap-1">
                            <Link
                              to={`/chains/${chain.id}`}
                              className="inline-flex h-9 w-9 items-center justify-center rounded-md text-slate-700 hover:bg-slate-100"
                              title="View details"
                            >
                              <Eye className="h-4 w-4" />
                            </Link>
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Edit transaction"
                              onClick={() => openEdit(chain)}
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            {chain.status !== "archived" && (
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Archive transaction"
                                onClick={() => {
                                  if (window.confirm(`Archive ${chain.chain_code}?`)) {
                                    archiveMutation.mutate(chain.id);
                                  }
                                }}
                              >
                                <Archive className="h-4 w-4" />
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {chainsQuery.data.total_pages > 1 && (
                <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <span>
                    Page {chainsQuery.data.page} of {chainsQuery.data.total_pages} (
                    {chainsQuery.data.total} total)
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
                      disabled={page >= chainsQuery.data.total_pages}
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
                <CardTitle>
                  {editingChain
                    ? `Edit ${editingChain.chain_code}`
                    : "Create Transaction"}
                </CardTitle>
                <CardDescription>
                  Transaction codes (e.g. TR-0001) are generated atomically by the backend.
                </CardDescription>
              </div>
              <Button variant="ghost" size="icon" onClick={() => setModalOpen(false)}>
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
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Buyer *
                  </label>
                  <select
                    required
                    value={form.counterparty_id}
                    onChange={(e) => setForm({ ...form, counterparty_id: e.target.value })}
                    className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Select a buyer...</option>
                    {buyers.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                        {b.company_name ? ` — ${b.company_name}` : ""}
                      </option>
                    ))}
                  </select>
                  {buyers.length === 0 && (
                    <p className="mt-1 text-[11px] text-amber-700">
                      No active buyers yet.{" "}
                      <Link to="/counterparties" className="underline font-medium">
                        Add a buyer first
                      </Link>
                      .
                    </p>
                  )}
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Transaction Title *
                  </label>
                  <input
                    required
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    placeholder="Q4 CNC Parts Supply Order"
                    className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Description
                  </label>
                  <textarea
                    rows={2}
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                    className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Date *</label>
                    <input
                      type="date"
                      required
                      value={form.transaction_date}
                      onChange={(e) => setForm({ ...form, transaction_date: e.target.value })}
                      className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Expected Amount
                    </label>
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      value={form.expected_amount}
                      onChange={(e) => setForm({ ...form, expected_amount: e.target.value })}
                      placeholder="Optional"
                      className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Currency
                    </label>
                    <input
                      maxLength={3}
                      value={form.currency}
                      onChange={(e) =>
                        setForm({ ...form, currency: e.target.value.toUpperCase() })
                      }
                      className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Status</label>
                  <select
                    value={form.status}
                    onChange={(e) => setForm({ ...form, status: e.target.value as ChainStatus })}
                    className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {CHAIN_STATUS_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" disabled={saveMutation.isPending || buyers.length === 0}>
                    {saveMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                    {editingChain ? "Save Changes" : "Create Transaction"}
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
