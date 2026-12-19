import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { CheckCircle2, MapPin, Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

function money(val: number, currency = "INR") {
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency }).format(val);
  } catch {
    return `${currency} ${val.toFixed(2)}`;
  }
}

export function CartCheckoutPage() {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [selectedAddrId, setSelectedAddrId] = useState("");
  const [showNewAddr, setShowNewAddr] = useState(false);
  const [addr, setAddr] = useState({ recipient_name: "", phone: "", street_address: "", city: "", state: "", pin_code: "" });
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState<{ checkout_reference: string; orders: Array<{ po_number: string; total_amount: number }> } | null>(null);

  const cartQ = useQuery({
    queryKey: ["marketplace-cart", orgId],
    queryFn: () => apiClient.getCart(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const addrQ = useQuery({
    queryKey: ["marketplace-addresses", orgId],
    queryFn: () => apiClient.listDeliveryAddresses(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["marketplace-cart"] });
    void queryClient.invalidateQueries({ queryKey: ["marketplace-addresses"] });
  };

  const qtyMut = useMutation({
    mutationFn: ({ id, q }: { id: string; q: number }) => apiClient.updateCartItem(token, id, q, orgId),
    onSuccess: refresh,
    onError: (e: Error) => setErr(e.message),
  });
  const rmMut = useMutation({
    mutationFn: (id: string) => apiClient.removeCartItem(token, id, orgId),
    onSuccess: refresh,
  });
  const addAddrMut = useMutation({
    mutationFn: () => apiClient.createDeliveryAddress(token, { ...addr, is_default: true }, orgId),
    onSuccess: (created) => {
      setSelectedAddrId(created.id);
      setShowNewAddr(false);
      refresh();
    },
    onError: (e: Error) => setErr(e.message),
  });
  const checkoutMut = useMutation({
    mutationFn: () =>
      apiClient.marketplaceCheckout(token, { delivery_address_id: activeAddrId, notes: notes || undefined }, orgId),
    onSuccess: (res) => {
      setConfirmed(res);
      setErr(null);
      refresh();
    },
    onError: (e: Error) => setErr(e.message),
  });

  const addresses = addrQ.data ?? [];
  const activeAddrId = selectedAddrId || addresses[0]?.id || "";
  const cart = cartQ.data;

  if (confirmed) {
    return (
      <div className="mx-auto max-w-xl py-12">
        <Card className="border-emerald-200 bg-emerald-50">
          <CardContent className="space-y-4 p-8 text-center">
            <CheckCircle2 className="mx-auto h-12 w-12 text-emerald-600" />
            <h1 className="text-2xl font-bold text-navy-900">Order Confirmed</h1>
            <p className="text-sm text-slate-600">
              Checkout Reference: <span className="font-mono font-bold text-navy-900">{confirmed.checkout_reference}</span>
            </p>
            <div className="space-y-1 text-xs text-slate-700">
              {confirmed.orders.map((o) => (
                <div key={o.po_number}>{o.po_number} — {money(o.total_amount)} (Awaiting seller confirmation, Unpaid)</div>
              ))}
            </div>
            <div className="flex justify-center gap-3 pt-2">
              <Link to="/orders"><Button>View My Orders</Button></Link>
              <Link to="/marketplace"><Button variant="outline">Continue Shopping</Button></Link>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Shopping Cart &amp; Checkout</h1>
          <p className="text-sm text-slate-500">Multi-seller checkout creates separate seller-specific orders under one checkout reference.</p>
        </div>
        <Link to="/marketplace"><Button variant="outline" size="sm">Continue Shopping</Button></Link>
      </div>

      {err && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{err}</div>}

      {(cart?.items ?? []).length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center">
            <ShoppingBag className="mx-auto mb-3 h-10 w-10 text-slate-300" />
            <p className="text-sm text-slate-500">Your shopping cart is empty.</p>
            <Link to="/marketplace" className="mt-4 inline-block"><Button size="sm">Browse Marketplace</Button></Link>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-2">
            {(cart?.items ?? []).map((it) => (
              <Card key={it.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4">
                  <div>
                    <div className="font-bold text-navy-900">{it.product_name}</div>
                    <div className="text-xs text-emerald-700">Seller: {it.seller_name}</div>
                    <div className="text-xs text-slate-500">{money(it.unit_price, it.currency)} each · Stock: {it.available_quantity}</div>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="flex items-center rounded-lg border border-slate-200">
                      <button type="button" className="p-1.5 hover:bg-slate-100" onClick={() => it.quantity > 1 && qtyMut.mutate({ id: it.id, q: it.quantity - 1 })}><Minus className="h-3.5 w-3.5" /></button>
                      <span className="px-3 text-sm font-semibold">{it.quantity}</span>
                      <button type="button" className="p-1.5 hover:bg-slate-100" onClick={() => qtyMut.mutate({ id: it.id, q: it.quantity + 1 })}><Plus className="h-3.5 w-3.5" /></button>
                    </div>
                    <div className="w-24 text-right text-sm font-bold text-navy-900">{money(it.line_total, it.currency)}</div>
                    <button type="button" onClick={() => rmMut.mutate(it.id)} className="text-slate-400 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>
                  </div>
                </CardContent>
              </Card>
            ))}

            {/* Delivery Address */}
            <Card className="border-slate-200">
              <CardContent className="space-y-3 p-5">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-1.5 text-sm font-bold text-navy-900"><MapPin className="h-4 w-4" /> Delivery Address</h2>
                  <Button size="sm" variant="outline" onClick={() => setShowNewAddr(!showNewAddr)}>{showNewAddr ? "Close" : "+ Add Address"}</Button>
                </div>
                {showNewAddr && (
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <input placeholder="Recipient / Company *" value={addr.recipient_name} onChange={(e) => setAddr({ ...addr, recipient_name: e.target.value })} className="rounded-lg border border-slate-200 p-2 text-xs" />
                    <input placeholder="Mobile Number *" value={addr.phone} onChange={(e) => setAddr({ ...addr, phone: e.target.value })} className="rounded-lg border border-slate-200 p-2 text-xs" />
                    <input placeholder="Street / Factory Address *" value={addr.street_address} onChange={(e) => setAddr({ ...addr, street_address: e.target.value })} className="rounded-lg border border-slate-200 p-2 text-xs sm:col-span-2" />
                    <input placeholder="City *" value={addr.city} onChange={(e) => setAddr({ ...addr, city: e.target.value })} className="rounded-lg border border-slate-200 p-2 text-xs" />
                    <input placeholder="State *" value={addr.state} onChange={(e) => setAddr({ ...addr, state: e.target.value })} className="rounded-lg border border-slate-200 p-2 text-xs" />
                    <input placeholder="PIN Code *" value={addr.pin_code} onChange={(e) => setAddr({ ...addr, pin_code: e.target.value })} className="rounded-lg border border-slate-200 p-2 text-xs" />
                    <Button size="sm" onClick={() => addAddrMut.mutate()} disabled={!addr.recipient_name || !addr.phone || !addr.street_address}>Save Address</Button>
                  </div>
                )}
                {addresses.map((a) => (
                  <label key={a.id} className={`flex cursor-pointer items-start gap-2 rounded-xl border p-3 text-xs ${activeAddrId === a.id ? "border-navy-900 bg-slate-50" : "border-slate-200"}`}>
                    <input type="radio" checked={activeAddrId === a.id} onChange={() => setSelectedAddrId(a.id)} className="mt-0.5" />
                    <span><strong className="text-navy-900">{a.recipient_name}</strong> · {a.phone}<br />{a.street_address}, {a.city}, {a.state} {a.pin_code}</span>
                  </label>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card className="h-fit border-slate-200">
            <CardContent className="space-y-4 p-5">
              <h2 className="text-base font-bold text-navy-900">Order Summary</h2>
              <div className="space-y-1.5 text-sm">
                <div className="flex justify-between text-slate-600"><span>Subtotal</span><span>{money(cart?.subtotal ?? 0)}</span></div>
                <div className="flex justify-between text-slate-600"><span>Estimated Tax</span><span>{money(cart?.tax_total ?? 0)}</span></div>
                <div className="flex justify-between border-t border-slate-200 pt-2 text-base font-bold text-navy-900"><span>Total</span><span>{money(cart?.estimated_total ?? 0)}</span></div>
              </div>
              <textarea placeholder="Delivery instructions (optional)" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} className="w-full rounded-xl border border-slate-200 p-2.5 text-xs" />
              <Button className="w-full" disabled={!activeAddrId || checkoutMut.isPending} onClick={() => checkoutMut.mutate()}>
                Confirm &amp; Place Order
              </Button>
              <p className="text-[11px] text-slate-400">Orders are created with status Unpaid until a verified payment is recorded.</p>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
