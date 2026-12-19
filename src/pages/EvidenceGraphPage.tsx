import { useMemo, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Link2,
  Loader2,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { apiClient, type LinkType } from "@/lib/api";
import { formatCurrency, formatDate, formatDocumentCategory } from "@/lib/format";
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

const CATEGORY_ORDER: Record<string, number> = {
  purchase_order: 0,
  delivery_challan: 1,
  acceptance_record: 2,
  invoice: 3,
  payment_record: 4,
  other: 5,
};

const EDGE_COLORS: Record<string, string> = {
  confirmed: "#059669",
  suggested: "#d97706",
  rejected: "#dc2626",
};

export function EvidenceGraphPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [selectedChainId, setSelectedChainId] = useState(searchParams.get("chainId") ?? "");
  const [srcDocId, setSrcDocId] = useState("");
  const [dstDocId, setDstDocId] = useState("");
  const [linkType, setLinkType] = useState<LinkType>("fulfills");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const chainsQuery = useQuery({
    queryKey: ["chains-options", orgId],
    queryFn: () =>
      apiClient.listChains(token, { include_archived: false, page: 1, page_size: 100 }, orgId),
    enabled: Boolean(token && orgId),
  });

  const graphQuery = useQuery({
    queryKey: ["evidence-graph", orgId, selectedChainId],
    queryFn: () => apiClient.getEvidenceGraph(token, selectedChainId, orgId),
    enabled: Boolean(token && orgId && selectedChainId),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["evidence-graph", orgId, selectedChainId] });
  };

  const matchMutation = useMutation({
    mutationFn: () => apiClient.matchDocuments(token, selectedChainId, orgId),
    onSuccess: (created) => {
      invalidate();
      setBanner({
        type: "success",
        text: `Matcher completed: ${created.length} new suggested link(s) created.`,
      });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const createLinkMutation = useMutation({
    mutationFn: () =>
      apiClient.createEvidenceLink(
        token,
        selectedChainId,
        {
          source_document_id: srcDocId,
          target_document_id: dstDocId,
          link_type: linkType,
          status: "confirmed",
        },
        orgId
      ),
    onSuccess: () => {
      invalidate();
      setSrcDocId("");
      setDstDocId("");
      setBanner({ type: "success", text: "Manual link created and confirmed." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const updateLinkMutation = useMutation({
    mutationFn: ({ linkId, status }: { linkId: string; status: "confirmed" | "rejected" }) =>
      apiClient.updateEvidenceLink(token, linkId, { status }, orgId),
    onSuccess: (_res, vars) => {
      invalidate();
      setBanner({ type: "success", text: `Link marked as ${vars.status}.` });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const deleteLinkMutation = useMutation({
    mutationFn: (linkId: string) => apiClient.deleteEvidenceLink(token, linkId, orgId),
    onSuccess: () => {
      invalidate();
      setBanner({ type: "success", text: "Link removed." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const { flowNodes, flowEdges } = useMemo(() => {
    const graph = graphQuery.data;
    if (!graph) return { flowNodes: [] as Node[], flowEdges: [] as Edge[] };

    const rowCounts: Record<number, number> = {};
    const nodes: Node[] = [];

    for (const n of graph.nodes) {
      const col = CATEGORY_ORDER[n.doc_type] ?? 5;
      const row = rowCounts[col] ?? 0;
      rowCounts[col] = row + 1;

      const borderColor =
        n.verification_status === "verified"
          ? "#059669"
          : n.verification_status === "rejected"
            ? "#dc2626"
            : "#0B1220";

      nodes.push({
        id: n.id,
        position: { x: col * 240, y: row * 150 + 30 },
        data: {
          label: (
            <div className="w-48 text-left">
              <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-700">
                {formatDocumentCategory(n.doc_type)}
              </div>
              <div className="mt-0.5 truncate text-xs font-semibold text-navy-900">
                {n.document_number || n.file_name}
              </div>
              <div className="mt-1 flex items-center justify-between text-[10px] text-slate-500">
                <span>{n.document_date ? formatDate(n.document_date) : "No date"}</span>
                {n.quantity !== null ? (
                  <span className="font-medium text-navy-900">{n.quantity} u</span>
                ) : n.amount !== null ? (
                  <span className="font-medium text-navy-900">
                    {formatCurrency(n.amount, n.currency)}
                  </span>
                ) : null}
              </div>
              <div className="mt-1 text-[10px] font-medium uppercase text-slate-600">
                {n.verification_status}
              </div>
            </div>
          ),
        },
        style: {
          border: `2px solid ${borderColor}`,
          borderRadius: 10,
          background: "#ffffff",
          padding: 10,
          boxShadow: "0 1px 3px rgba(0,0,0,0.08)",
        },
      });
    }

    // Add missing placeholder nodes
    for (const missingCat of graph.missing_categories) {
      const col = CATEGORY_ORDER[missingCat] ?? 5;
      nodes.push({
        id: `missing-${missingCat}`,
        position: { x: col * 240, y: 30 },
        draggable: false,
        data: {
          label: (
            <div className="w-44 text-center">
              <div className="text-[10px] font-bold uppercase text-amber-700">Missing</div>
              <div className="mt-0.5 text-xs font-medium text-slate-600">
                {formatDocumentCategory(missingCat)}
              </div>
            </div>
          ),
        },
        style: {
          border: "2px dashed #d97706",
          borderRadius: 10,
          background: "#fffbeb",
          padding: 10,
        },
      });
    }

    const edges: Edge[] = graph.links.map((lk) => {
      const color = EDGE_COLORS[lk.status] ?? "#64748b";
      return {
        id: lk.id,
        source: lk.source_document_id,
        target: lk.target_document_id,
        label: `${lk.link_type} (${lk.status})`,
        animated: lk.status === "suggested",
        markerEnd: { type: MarkerType.ArrowClosed, color },
        style: {
          stroke: color,
          strokeWidth: lk.status === "confirmed" ? 2.5 : 1.75,
          strokeDasharray: lk.status === "suggested" ? "5 4" : undefined,
        },
        labelStyle: { fontSize: 10, fill: color, fontWeight: 600 },
      };
    });

    return { flowNodes: nodes, flowEdges: edges };
  }, [graphQuery.data]);

  function handleSelectChain(id: string) {
    setSelectedChainId(id);
    setBanner(null);
    if (id) setSearchParams({ chainId: id });
    else setSearchParams({});
  }

  function handleManualLink(e: FormEvent) {
    e.preventDefault();
    if (!srcDocId || !dstDocId) return;
    createLinkMutation.mutate();
  }

  const chains = chainsQuery.data?.items ?? [];
  const graph = graphQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Evidence Graph</h2>
          <p className="text-sm text-slate-500">
            Interactive transaction evidence chain linking PO, DC, AR, Invoice, and Payments.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedChainId}
            onChange={(e) => handleSelectChain(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-navy-900"
          >
            <option value="">Select transaction...</option>
            {chains.map((c) => (
              <option key={c.id} value={c.id}>
                {c.chain_code} — {c.title}
              </option>
            ))}
          </select>

          {selectedChainId && (
            <Button
              size="sm"
              onClick={() => matchMutation.mutate()}
              disabled={matchMutation.isPending}
            >
              {matchMutation.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              Suggest Links
            </Button>
          )}
        </div>
      </div>

      {banner && (
        <div
          className={`flex items-center gap-2 rounded-md border p-3 text-xs ${
            banner.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-red-200 bg-red-50 text-red-800"
          }`}
        >
          {banner.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          ) : (
            <AlertCircle className="h-4 w-4 text-red-600" />
          )}
          <span>{banner.text}</span>
        </div>
      )}

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-4 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600">
        <span className="font-semibold text-navy-900">Legend:</span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-600" /> Confirmed Link / Verified Node
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Suggested Link / Missing Evidence
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-red-600" /> Rejected
        </span>
      </div>

      {!selectedChainId ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-slate-500">
            Select a transaction above to inspect its evidence graph.
          </CardContent>
        </Card>
      ) : graphQuery.isLoading ? (
        <div className="flex items-center justify-center py-16 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading evidence graph...
        </div>
      ) : graphQuery.error ? (
        <div className="rounded-md border border-red-200 bg-red-50 p-4 text-xs text-red-800">
          {(graphQuery.error as Error).message}
        </div>
      ) : (
        <>
          <Card className="overflow-hidden">
            <div className="h-[460px] w-full bg-slate-50">
              <ReactFlow
                nodes={flowNodes}
                edges={flowEdges}
                fitView
                onNodeClick={(_evt, node) => {
                  if (!node.id.startsWith("missing-")) {
                    navigate(`/documents/${node.id}/review`);
                  }
                }}
              >
                <Background />
                <Controls />
              </ReactFlow>
            </div>
          </Card>

          <div className="grid gap-5 lg:grid-cols-2">
            {/* Link Review Panel */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm">Relationships &amp; Review</CardTitle>
                <CardDescription>
                  Confirm or reject suggested links before reconciliation.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {!graph || graph.links.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No evidence links yet. Click <strong>Suggest Links</strong> or add a manual link.
                  </p>
                ) : (
                  graph.links.map((lk) => {
                    const src = graph.nodes.find((n) => n.id === lk.source_document_id);
                    const dst = graph.nodes.find((n) => n.id === lk.target_document_id);
                    return (
                      <div
                        key={lk.id}
                        className="rounded-md border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="font-medium text-navy-900">
                            {src ? formatDocumentCategory(src.doc_type) : "Doc"} →{" "}
                            {dst ? formatDocumentCategory(dst.doc_type) : "Doc"} ({lk.link_type})
                          </div>
                          <Badge
                            variant={
                              lk.status === "confirmed"
                                ? "success"
                                : lk.status === "rejected"
                                  ? "critical"
                                  : "warning"
                            }
                          >
                            {lk.status}
                            {lk.confidence !== null ? ` • ${Math.round(lk.confidence * 100)}%` : ""}
                          </Badge>
                        </div>
                        {lk.reasons.length > 0 && (
                          <div className="text-[11px] text-slate-600">{lk.reasons.join(" ")}</div>
                        )}
                        <div className="flex gap-1.5 pt-1">
                          {lk.status !== "confirmed" && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                updateLinkMutation.mutate({ linkId: lk.id, status: "confirmed" })
                              }
                            >
                              <Check className="h-3.5 w-3.5 text-emerald-600" />
                              Confirm
                            </Button>
                          )}
                          {lk.status !== "rejected" && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                updateLinkMutation.mutate({ linkId: lk.id, status: "rejected" })
                              }
                            >
                              <X className="h-3.5 w-3.5 text-amber-600" />
                              Reject
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="ghost"
                            className="text-red-600"
                            onClick={() => deleteLinkMutation.mutate(lk.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>

            {/* Manual Link Creator */}
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Link2 className="h-4 w-4 text-emerald-600" />
                  <CardTitle className="text-sm">Create Manual Link</CardTitle>
                </div>
                <CardDescription>
                  Connect two documents within {graph?.chain_code}.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleManualLink} className="space-y-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Source Document
                    </label>
                    <select
                      required
                      value={srcDocId}
                      onChange={(e) => setSrcDocId(e.target.value)}
                      className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="">Select source...</option>
                      {(graph?.nodes ?? []).map((n) => (
                        <option key={n.id} value={n.id}>
                          {formatDocumentCategory(n.doc_type)} — {n.document_number || n.file_name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Target Document
                    </label>
                    <select
                      required
                      value={dstDocId}
                      onChange={(e) => setDstDocId(e.target.value)}
                      className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="">Select target...</option>
                      {(graph?.nodes ?? []).map((n) => (
                        <option key={n.id} value={n.id}>
                          {formatDocumentCategory(n.doc_type)} — {n.document_number || n.file_name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Relationship Type
                    </label>
                    <select
                      value={linkType}
                      onChange={(e) => setLinkType(e.target.value as LinkType)}
                      className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="fulfills">Fulfills (PO → DC)</option>
                      <option value="accepts">Accepts (DC → AR)</option>
                      <option value="bills">Bills (AR/PO → Invoice)</option>
                      <option value="settles">Settles (Invoice → Payment)</option>
                    </select>
                  </div>

                  <Button
                    type="submit"
                    size="sm"
                    disabled={createLinkMutation.isPending || !srcDocId || !dstDocId}
                  >
                    Create Confirmed Link
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
