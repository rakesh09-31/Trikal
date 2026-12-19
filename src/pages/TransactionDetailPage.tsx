import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  Download,
  Eye,
  FileCheck2,
  GitBranch,
  IndianRupee,
  Loader2,
  Scale,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { apiClient, type DocumentItem } from "@/lib/api";
import {
  chainStatusVariant,
  formatChainStatus,
  formatCurrency,
  formatDate,
  formatDocumentCategory,
  formatFileSize,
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
import { DocumentPreviewModal } from "@/components/documents/DocumentPreviewModal";

export function TransactionDetailPage() {
  const { chainId } = useParams<{ chainId: string }>();
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [docError, setDocError] = useState<string | null>(null);
  const [passportMsg, setPassportMsg] = useState<string | null>(null);

  const passportsQuery = useQuery({
    queryKey: ["evidence-passports", orgId, chainId],
    queryFn: () => apiClient.listEvidencePassports(token, chainId!, orgId),
    enabled: Boolean(token && orgId && chainId),
  });

  const generatePassportMutation = useMutation({
    mutationFn: () => apiClient.generateEvidencePassport(token, chainId!, orgId),
    onSuccess: (report) => {
      void queryClient.invalidateQueries({ queryKey: ["evidence-passports", orgId, chainId] });
      setPassportMsg(`Generated ${report.report_code}.`);
      if (report.download_url) {
        window.open(report.download_url, "_blank", "noopener,noreferrer");
      }
    },
    onError: (err: Error) => setDocError(err.message),
  });

  const { data: chain, isLoading, error } = useQuery({
    queryKey: ["chain", orgId, chainId],
    queryFn: () => apiClient.getChain(token, chainId!, orgId),
    enabled: Boolean(token && orgId && chainId),
  });

  const docsQuery = useQuery({
    queryKey: ["documents", orgId, "chain", chainId],
    queryFn: () =>
      apiClient.listDocuments(token, { chain_id: chainId!, page: 1, page_size: 50 }, orgId),
    enabled: Boolean(token && orgId && chainId),
  });

  const deleteMutation = useMutation({
    mutationFn: (docId: string) => apiClient.deleteDocument(token, docId, orgId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (err: Error) => setDocError(err.message),
  });

  async function openPreview(doc: DocumentItem) {
    setPreviewDoc(doc);
    setPreviewUrl(null);
    setPreviewError(null);
    setPreviewLoading(true);
    try {
      const res = await apiClient.getDocument(token, doc.id, orgId);
      setPreviewUrl(res.signed_url);
    } catch (err) {
      setPreviewError(err instanceof Error ? err.message : "Failed to load preview.");
    } finally {
      setPreviewLoading(false);
    }
  }

  async function handleDownload(doc: DocumentItem) {
    try {
      const res = await apiClient.getDocumentDownloadUrl(token, doc.id, orgId);
      window.open(res.download_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setDocError(err instanceof Error ? err.message : "Failed to generate download link.");
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16 text-sm text-slate-500">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
        Loading transaction details...
      </div>
    );
  }

  if (error || !chain) {
    return (
      <div className="space-y-4">
        <Link
          to="/chains"
          className="inline-flex items-center gap-1.5 text-sm text-emerald-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Transactions
        </Link>
        <div className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {(error as Error | null)?.message || "Transaction not found."}
        </div>
      </div>
    );
  }

  const coverage = docsQuery.data?.coverage ?? [];
  const docs = docsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <Link
            to="/chains"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Transactions
          </Link>
          <div className="flex items-center gap-3">
            <h2 className="text-xl font-bold text-navy-900">{chain.title}</h2>
            <Badge variant={chainStatusVariant(chain.status)}>
              {formatChainStatus(chain.status)}
            </Badge>
          </div>
          <p className="font-mono text-xs text-slate-500">{chain.chain_code}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="secondary"
            disabled={generatePassportMutation.isPending}
            onClick={() => {
              setPassportMsg(null);
              setDocError(null);
              generatePassportMutation.mutate();
            }}
          >
            {generatePassportMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <FileCheck2 className="h-4 w-4" />
            )}
            Generate Evidence Passport
          </Button>
          <Link
            to={`/documents?chainId=${chain.id}&upload=1`}
            className="inline-flex h-9 items-center gap-2 rounded-md bg-emerald-600 px-4 text-sm font-medium text-white hover:bg-emerald-700"
          >
            <Upload className="h-4 w-4" />
            Upload Evidence
          </Link>
        </div>
      </div>

      {passportMsg && (
        <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <span>{passportMsg}</span>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Transaction Summary</CardTitle>
            <CardDescription>Core details stored in Supabase PostgreSQL.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-md border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-xs text-slate-500">Transaction Date</div>
                <div className="mt-1 text-sm font-medium text-navy-900">
                  {formatDate(chain.transaction_date)}
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-xs text-slate-500">Expected Amount</div>
                <div className="mt-1 text-sm font-semibold text-navy-900">
                  {formatCurrency(chain.expected_amount, chain.currency)}
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-xs text-slate-500">Created</div>
                <div className="mt-1 text-xs font-medium text-slate-700">
                  {formatDate(chain.created_at)}
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-xs text-slate-500">Last Updated</div>
                <div className="mt-1 text-xs font-medium text-slate-700">
                  {formatDate(chain.updated_at)}
                </div>
              </div>
            </div>

            <div>
              <div className="text-xs font-medium text-slate-500">Description</div>
              <p className="mt-1 text-sm text-slate-700">
                {chain.description || "No description provided."}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-emerald-600" />
              <CardTitle>Buyer Information</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-slate-600">
            {chain.buyer ? (
              <>
                <div className="text-sm font-semibold text-navy-900">{chain.buyer.name}</div>
                {chain.buyer.company_name && <div>{chain.buyer.company_name}</div>}
                <div>Email: {chain.buyer.email || "—"}</div>
                <div>Phone: {chain.buyer.phone || "—"}</div>
                <div className="font-mono">GSTIN: {chain.buyer.gstin || "—"}</div>
              </>
            ) : (
              <div>No buyer linked.</div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Evidence Coverage Indicators */}
      <Card>
        <CardHeader>
          <CardTitle>Evidence Coverage</CardTitle>
          <CardDescription>
            Presence of core transaction evidence categories from actual uploaded documents.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {docsQuery.isLoading ? (
            <div className="text-xs text-slate-500">Loading document coverage...</div>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {coverage.map((item) => (
                <div
                  key={item.category}
                  className={`rounded-md border p-3 ${
                    item.state === "missing"
                      ? "border-amber-200 bg-amber-50/60"
                      : "border-emerald-200 bg-emerald-50/60"
                  }`}
                >
                  <div className="text-xs font-medium text-slate-700">
                    {formatDocumentCategory(item.category)}
                  </div>
                  <div className="mt-1.5 flex items-center gap-1.5 text-xs font-semibold">
                    {item.state === "missing" ? (
                      <>
                        <AlertCircle className="h-3.5 w-3.5 text-amber-600" />
                        <span className="text-amber-800">Missing</span>
                      </>
                    ) : item.state === "multiple" ? (
                      <>
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                        <span className="text-emerald-800">Multiple ({item.count})</span>
                      </>
                    ) : (
                      <>
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                        <span className="text-emerald-800">Uploaded</span>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Transaction-Specific Documents Table */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Documents</CardTitle>
            <CardDescription>Files attached to {chain.chain_code}.</CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          {docError && (
            <div className="mb-3 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
              {docError}
            </div>
          )}
          {docsQuery.isLoading ? (
            <div className="flex items-center justify-center py-8 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
              Loading documents...
            </div>
          ) : docs.length === 0 ? (
            <div className="rounded-md border border-dashed border-slate-300 py-8 text-center text-xs text-slate-500">
              No documents uploaded for this transaction yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <th className="py-2.5 pr-4">File</th>
                    <th className="py-2.5 pr-4">Category</th>
                    <th className="py-2.5 pr-4">Size</th>
                    <th className="py-2.5 pr-4">Uploaded</th>
                    <th className="py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {docs.map((doc) => (
                    <tr key={doc.id} className="hover:bg-slate-50/70">
                      <td className="py-2.5 pr-4 font-medium text-navy-900">{doc.file_name}</td>
                      <td className="py-2.5 pr-4">
                        <Badge variant="navy">{formatDocumentCategory(doc.doc_type)}</Badge>
                      </td>
                      <td className="py-2.5 pr-4 text-xs text-slate-600">
                        {formatFileSize(doc.file_size_bytes)}
                      </td>
                      <td className="py-2.5 pr-4 text-xs text-slate-500">
                        {formatDate(doc.created_at)}
                      </td>
                      <td className="py-2.5 text-right">
                        <div className="inline-flex items-center gap-1">
                          <Link
                            to={`/documents/${doc.id}/review`}
                            className="inline-flex h-9 w-9 items-center justify-center rounded-md text-emerald-700 hover:bg-emerald-50"
                            title="Extract & Review with AI"
                          >
                            <Sparkles className="h-4 w-4" />
                          </Link>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Preview"
                            onClick={() => void openPreview(doc)}
                          >
                            <Eye className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Download"
                            onClick={() => void handleDownload(doc)}
                          >
                            <Download className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Delete"
                            className="text-red-600 hover:bg-red-50"
                            onClick={() => {
                              if (window.confirm(`Delete "${doc.file_name}"?`)) {
                                deleteMutation.mutate(doc.id);
                              }
                            }}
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
          )}
        </CardContent>
      </Card>

      {/* Historical Evidence Passports & Quick Module Links */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm">Evidence Passports &amp; Workflows</CardTitle>
              <CardDescription>
                Download historical PDF reports or open graph, reconciliation, and receivables views.
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to={`/evidence-graph?chainId=${chain.id}`}
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-navy-900 hover:bg-slate-50"
              >
                <GitBranch className="h-3.5 w-3.5 text-emerald-600" />
                Evidence Graph
              </Link>
              <Link
                to={`/reconciliation?chainId=${chain.id}`}
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-navy-900 hover:bg-slate-50"
              >
                <Scale className="h-3.5 w-3.5 text-emerald-600" />
                Reconciliation
              </Link>
              <Link
                to="/receivables"
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-navy-900 hover:bg-slate-50"
              >
                <IndianRupee className="h-3.5 w-3.5 text-emerald-600" />
                Receivables
              </Link>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {(passportsQuery.data ?? []).length === 0 ? (
            <p className="text-xs text-slate-500">
              No Evidence Passports generated yet for this transaction.
            </p>
          ) : (
            <div className="space-y-2">
              {(passportsQuery.data ?? []).map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                >
                  <div>
                    <div className="font-mono font-semibold text-navy-900">{p.report_code}</div>
                    <div className="text-[11px] text-slate-500">
                      {formatDate(p.created_at)} • {formatFileSize(p.file_size_bytes)}
                    </div>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      void apiClient
                        .downloadEvidencePassport(token, p.id, orgId)
                        .then((r) => {
                          if (r.download_url) {
                            window.open(r.download_url, "_blank", "noopener,noreferrer");
                          }
                        })
                        .catch((err: Error) => setDocError(err.message));
                    }}
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download
                  </Button>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <DocumentPreviewModal
        document={previewDoc}
        signedUrl={previewUrl}
        isLoading={previewLoading}
        error={previewError}
        onClose={() => {
          setPreviewDoc(null);
          setPreviewUrl(null);
        }}
        onDownload={(doc) => void handleDownload(doc)}
      />
    </div>
  );
}
