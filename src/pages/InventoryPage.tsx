import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Plus } from "lucide-react";
import { apiClient } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function InventoryPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"balances" | "warehouses" | "movements">("balances");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const [whCode, setWhCode] = useState("");
  const [whName, setWhName] = useState("");
  const [opType, setOpType] = useState<"receive" | "dispatch" | "reserve" | "release">("receive");
  const [opProductId, setOpProductId] = useState("");
  const [opWarehouseId, setOpWarehouseId] = useState("");
  const [opQty, setOpQty] = useState("10");
  const [opNote, setOpNote] = useState("");

  const summaryQ = useQuery({ queryKey: ["inv-summary", orgId], queryFn: () => apiClient.getInventorySummary(token, orgId), enabled: Boolean(token && orgId) });
  const balQ = useQuery({ queryKey: ["inv-balances", orgId], queryFn: () => apiClient.listInventory(token, orgId), enabled: Boolean(token && orgId) });
  const whQ = useQuery({ queryKey: ["warehouses", orgId], queryFn: () => apiClient.listWarehouses(token, orgId), enabled: Boolean(token && orgId) });
  const movQ = useQuery({ queryKey: ["inv-movements", orgId], queryFn: () => apiClient.listInventoryMovements(token, orgId), enabled: Boolean(token && orgId) });
  const prodQ = useQuery({ queryKey: ["products-mine", orgId], queryFn: () => apiClient.listProducts(token, { mine_only: true }, orgId), enabled: Boolean(token && orgId) });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["inv-summary"] });
    void queryClient.invalidateQueries({ queryKey: ["inv-balances"] });
    void queryClient.invalidateQueries({ queryKey: ["inv-movements"] });
    void queryClient.invalidateQueries({ queryKey: ["warehouses"] });
    void queryClient.invalidateQueries({ queryKey: ["products"] });
  };

  const createWhMutation = useMutation({
    mutationFn: () => apiClient.createWarehouse(token, { code: whCode.trim(), name: whName.trim() }, orgId),
    onSuccess: () => {
      invalidate();
      setWhCode("");
      setWhName("");
      setBanner({ type: "success", text: "Warehouse created." });
    },
    onError: (e: Error) => setBanner({ type: "error", text: e.message }),
  });

  const stockOpMutation = useMutation({
    mutationFn: () =>
      apiClient.stockOp(
        token,
        opType,
        { product_id: opProductId, warehouse_id: opWarehouseId, quantity: Number(opQty), reference_note: opNote.trim() || undefined },
        orgId
      ),
    onSuccess: () => {
      invalidate();
      setOpNote("");
      setBanner({ type: "success", text: `Inventory ${opType} recorded with movement audit entry.` });
    },
    onError: (e: Error) => setBanner({ type: "error", text: e.message }),
  });

  function handleStockOp(e: FormEvent) {
    e.preventDefault();
    setBanner(null);
    stockOpMutation.mutate();
  }

  const s = summaryQ.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Inventory &amp; Warehouses</h2>
          <p className="text-sm text-slate-500">
            Non-negative stock tracking with an immutable movement history.
          </p>
        </div>
        <div className="flex gap-1.5">
          {(["balances", "warehouses", "movements"] as const).map((t) => (
            <Button key={t} size="sm" variant={tab === t ? "secondary" : "outline"} onClick={() => setTab(t)} className="capitalize">
              {t}
            </Button>
          ))}
        </div>
      </div>

      {banner && (
        <div className={`flex items-center gap-2 rounded-md border p-3 text-xs ${banner.type === "success" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-red-200 bg-red-50 text-red-800"}`}>
          {banner.type === "success" ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
          <span>{banner.text}</span>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card><CardHeader className="pb-2"><CardDescription className="text-xs">Total SKUs</CardDescription><CardTitle className="text-xl font-bold">{s?.total_skus ?? "—"}</CardTitle></CardHeader></Card>
        <Card><CardHeader className="pb-2"><CardDescription className="text-xs">Warehouses</CardDescription><CardTitle className="text-xl font-bold">{s?.total_warehouses ?? "—"}</CardTitle></CardHeader></Card>
        <Card><CardHeader className="pb-2"><CardDescription className="text-xs">Available Qty</CardDescription><CardTitle className="text-xl font-bold text-emerald-700">{s?.total_available_qty ?? "—"}</CardTitle></CardHeader></Card>
        <Card><CardHeader className="pb-2"><CardDescription className="text-xs">Reserved Qty</CardDescription><CardTitle className="text-xl font-bold text-amber-700">{s?.total_reserved_qty ?? "—"}</CardTitle></CardHeader></Card>
      </div>

      {tab === "balances" && (
        <div className="grid gap-5 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader><CardTitle className="text-sm">Stock Balances</CardTitle></CardHeader>
            <CardContent>
              {(balQ.data ?? []).length === 0 ? (
                <p className="text-xs text-slate-500">No inventory balances yet. Create a warehouse and receive stock.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-2 pr-3">Product</th><th className="py-2 pr-3">Warehouse</th><th className="py-2 pr-3 text-right">Available</th><th className="py-2 text-right">Reserved</th></tr></thead>
                    <tbody className="divide-y divide-slate-100">
                      {(balQ.data ?? []).map((b) => (
                        <tr key={b.id}>
                          <td className="py-2 pr-3 font-medium text-navy-900">{b.product_name} <span className="font-mono text-slate-400">({b.product_sku})</span></td>
                          <td className="py-2 pr-3">{b.warehouse_name}</td>
                          <td className="py-2 pr-3 text-right font-semibold text-emerald-700">{b.available_qty}</td>
                          <td className="py-2 text-right font-semibold text-amber-700">{b.reserved_qty}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-sm">Record Stock Movement</CardTitle></CardHeader>
            <CardContent>
              <form onSubmit={handleStockOp} className="space-y-3 text-xs">
                <select value={opType} onChange={(e) => setOpType(e.target.value as typeof opType)} className="w-full rounded border border-slate-300 bg-white px-2.5 py-2">
                  <option value="receive">Receive Stock</option>
                  <option value="dispatch">Dispatch Stock</option>
                  <option value="reserve">Reserve Stock</option>
                  <option value="release">Release Reserved</option>
                </select>
                <select required value={opProductId} onChange={(e) => setOpProductId(e.target.value)} className="w-full rounded border border-slate-300 bg-white px-2.5 py-2">
                  <option value="">Select product...</option>
                  {(prodQ.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>)}
                </select>
                <select required value={opWarehouseId} onChange={(e) => setOpWarehouseId(e.target.value)} className="w-full rounded border border-slate-300 bg-white px-2.5 py-2">
                  <option value="">Select warehouse...</option>
                  {(whQ.data ?? []).map((w) => <option key={w.id} value={w.id}>{w.name} ({w.code})</option>)}
                </select>
                <input required type="number" min="0.01" step="0.01" value={opQty} onChange={(e) => setOpQty(e.target.value)} className="w-full rounded border border-slate-300 px-2.5 py-2" placeholder="Quantity" />
                <input value={opNote} onChange={(e) => setOpNote(e.target.value)} className="w-full rounded border border-slate-300 px-2.5 py-2" placeholder="Reference note (optional)" />
                <Button type="submit" size="sm" className="w-full" disabled={stockOpMutation.isPending}>Submit Movement</Button>
              </form>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "warehouses" && (
        <div className="grid gap-5 md:grid-cols-2">
          <Card>
            <CardHeader><CardTitle className="text-sm">Your Warehouses</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-xs">
              {(whQ.data ?? []).length === 0 ? (
                <p className="text-slate-500">No warehouses added yet.</p>
              ) : (
                (whQ.data ?? []).map((w) => (
                  <div key={w.id} className="flex items-center justify-between rounded border border-slate-200 p-3">
                    <div><div className="font-semibold text-navy-900">{w.name}</div><div className="font-mono text-slate-500">{w.code}</div></div>
                    <Badge variant={w.is_active ? "success" : "default"}>{w.is_active ? "Active" : "Inactive"}</Badge>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-sm">Add Warehouse</CardTitle></CardHeader>
            <CardContent className="space-y-3 text-xs">
              <input value={whCode} onChange={(e) => setWhCode(e.target.value)} placeholder="Code (e.g. WH-PUNE)" className="w-full rounded border border-slate-300 px-3 py-2 font-mono" />
              <input value={whName} onChange={(e) => setWhName(e.target.value)} placeholder="Warehouse Name" className="w-full rounded border border-slate-300 px-3 py-2" />
              <Button size="sm" onClick={() => createWhMutation.mutate()} disabled={!whCode.trim() || !whName.trim()}>
                <Plus className="h-4 w-4" />
                Create Warehouse
              </Button>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "movements" && (
        <Card>
          <CardHeader><CardTitle className="text-sm">Inventory Movement History</CardTitle></CardHeader>
          <CardContent>
            {(movQ.data ?? []).length === 0 ? (
              <p className="text-xs text-slate-500">No stock movements recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-2 pr-3">Date</th><th className="py-2 pr-3">Product</th><th className="py-2 pr-3">Type</th><th className="py-2 pr-3 text-right">Qty</th><th className="py-2 pr-3 text-right">Prev → New</th><th className="py-2">Note</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {(movQ.data ?? []).map((m) => (
                      <tr key={m.id}>
                        <td className="py-2 pr-3 text-slate-500">{formatDate(m.created_at)}</td>
                        <td className="py-2 pr-3 font-medium text-navy-900">{m.product_name || m.product_id.slice(0, 8)}</td>
                        <td className="py-2 pr-3"><Badge variant="navy">{m.movement_type}</Badge></td>
                        <td className="py-2 pr-3 text-right font-semibold">{m.quantity}</td>
                        <td className="py-2 pr-3 text-right font-mono">{m.previous_available} → {m.new_available}</td>
                        <td className="py-2 text-slate-500">{m.reference_note || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
