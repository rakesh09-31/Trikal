import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Save,
  Sparkles,
  XCircle,
} from "lucide-react";
import { apiClient, type DocumentCategory } from "@/lib/api";
import {
  DOCUMENT_CATEGORY_OPTIONS,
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

export function DocumentReviewPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [editedDocType, setEditedDocType] = useState<DocumentCategory>("other");
  const [editedFields, setEditedFields] = useState<Record<string, string>>({});
  const [note, setNote] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const docQuery = useQuery({
    queryKey: ["document", orgId, documentId],
    queryFn: () => apiClient.getDocument(token, documentId!, orgId),
    enabled: Boolean(token && orgId && documentId),
  });

  const extractionQuery = useQuery({
    queryKey: ["document-extraction", orgId, documentId],
    queryFn: () => apiClient.getExtraction(token, documentId!, orgId),
    enabled: Boolean(token && orgId && documentId),
  });

  useEffect(() => {
    const ext = extractionQuery.data;
    if (!ext) return;
    setEditedDocType((ext.detected_doc_type || ext.doc_type || "other") as DocumentCategory);
    const flat: Record<string, string> = {};
    Object.entries(ext.fields || {}).forEach(([k, v]) => {
      flat[k] = v === null || v === undefined ? "" : String(v);
    });
    setEditedFields(flat);
    setNote(ext.verification_note ?? "");
  }, [extractionQuery.data]);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["document-extraction", orgId, documentId] });
    void queryClient.invalidateQueries({ queryKey: ["document", orgId, documentId] });
    void queryClient.invalidateQueries({ queryKey: ["documents"] });
  };

  const extractMutation = useMutation({
    mutationFn: (force: boolean) =>
      force
        ? apiClient.reprocessDocument(token, documentId!, orgId)
        : apiClient.extractDocument(token, documentId!, orgId),
    onSuccess: () => {
      invalidate();
      setBanner({ type: "success", text: "Extraction pipeline completed." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      apiClient.patchExtraction(
        token,
        documentId!,
        {
          detected_doc_type: editedDocType,
          fields: Object.fromEntries(
            Object.entries(editedFields).map(([k, v]) => [k, v.trim() === "" ? null : v.trim()])
          ),
          note: note.trim() || undefined,
        },
        orgId
      ),
    onSuccess: () => {
      invalidate();
      setBanner({ type: "success", text: "Corrections saved." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const verifyMutation = useMutation({
    mutationFn: () =>
      apiClient.verifyDocument(
        token,
        documentId!,
        { confirmed_doc_type: editedDocType, note: note.trim() || undefined },
        orgId
      ),
    onSuccess: () => {
      invalidate();
      setBanner({ type: "success", text: "Document marked as verified." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const rejectMutation = useMutation({
    mutationFn: () =>
      apiClient.rejectDocument(token, documentId!, { note: note.trim() || undefined }, orgId),
    onSuccess: () => {
      invalidate();
      setBanner({ type: "success", text: "Extraction rejected." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  const doc = docQuery.data;
  const ext = extractionQuery.data;
  const busy =
    extractMutation.isPending ||
    saveMutation.isPending ||
    verifyMutation.isPending ||
    rejectMutation.isPending;

  if (docQuery.isLoading || extractionQuery.isLoading) {
    return (
      <div className="flex items-center justify-center py-16 text-sm text-slate-500">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
        Loading Document Intelligence workspace...
      </div>
    );
  }

  if (docQuery.error || !doc) {
    return (
      <div className="space-y-4">
        <Link to="/documents" className="inline-flex items-center gap-1.5 text-sm text-emerald-700 hover:underline">
          <ArrowLeft className="h-4 w-4" />
          Back to Documents
        </Link>
        <div className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {(docQuery.error as Error | null)?.message || "Document not found."}
        </div>
      </div>
    );
  }

  const tracesByField = new Map(
    (ext?.field_traces ?? []).map((t) => [t.field_name, t])
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link to="/documents" className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700 hover:underline">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Documents
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-2.5">
            <h2 className="text-lg font-bold text-navy-900">{doc.file_name}</h2>
            <Badge
              variant={
                ext?.verification_status === "verified"
                  ? "success"
                  : ext?.verification_status === "rejected"
                    ? "critical"
                    : "warning"
              }
            >
              {ext?.verification_status ?? "pending"}
            </Badge>
            <Badge variant="navy">{ext?.document_status ?? doc.status}</Badge>
          </div>
          <p className="text-xs text-slate-500">
            {formatDocumentCategory(doc.doc_type)} • {formatFileSize(doc.file_size_bytes)} •{" "}
            {doc.chain_code ?? "No chain"}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            onClick={() => extractMutation.mutate(false)}
            disabled={busy}
          >
            {extractMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            Extract with AI
          </Button>
          {ext?.latest_job && (
            <Button
              size="sm"
              variant="outline"
              onClick={() => extractMutation.mutate(true)}
              disabled={busy}
            >
              <RefreshCw className="h-4 w-4" />
              Re-run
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

      <div className="grid gap-5 lg:grid-cols-2">
        {/* LEFT PANEL: Original Document Preview */}
        <Card className="flex flex-col">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Original Document Preview</CardTitle>
            <CardDescription>Source file served via short-lived signed URL.</CardDescription>
          </CardHeader>
          <CardContent className="flex-1">
            {!doc.signed_url ? (
              <div className="py-12 text-center text-xs text-slate-500">
                No signed preview URL available.
              </div>
            ) : doc.mime_type === "application/pdf" ? (
              <iframe
                src={doc.signed_url}
                title={doc.file_name}
                className="h-[68vh] w-full rounded border border-slate-200 bg-slate-100"
              />
            ) : doc.mime_type.startsWith("image/") ? (
              <img
                src={doc.signed_url}
                alt={doc.file_name}
                className="max-h-[68vh] w-full rounded border border-slate-200 object-contain bg-slate-50"
              />
            ) : (
              <div className="rounded border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600 whitespace-pre-wrap max-h-[68vh] overflow-auto font-mono">
                {ext?.ocr_preview || "CSV/text preview available after extraction."}
              </div>
            )}
          </CardContent>
        </Card>

        {/* RIGHT PANEL: Extraction Review & Human Verification */}
        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between gap-2">
                <CardTitle className="text-sm">Classification &amp; Extracted Fields</CardTitle>
                {ext?.classification_confidence !== null &&
                  ext?.classification_confidence !== undefined && (
                    <Badge
                      variant={ext.classification_confidence >= 0.75 ? "success" : "warning"}
                    >
                      Confidence: {Math.round(ext.classification_confidence * 100)}%
                    </Badge>
                  )}
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Document Category
                </label>
                <select
                  value={editedDocType}
                  onChange={(e) => setEditedDocType(e.target.value as DocumentCategory)}
                  className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {DOCUMENT_CATEGORY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              {ext && ext.missing_fields.length > 0 && (
                <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <div className="font-semibold">Missing Expected Fields</div>
                  <div className="mt-1 font-mono text-[11px]">
                    {ext.missing_fields.join(", ")}
                  </div>
                </div>
              )}

              {ext && ext.warnings.length > 0 && (
                <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 space-y-1">
                  <div className="font-semibold">Extraction Warnings</div>
                  {ext.warnings.map((w, i) => (
                    <div key={i}>• {w}</div>
                  ))}
                </div>
              )}

              {Object.keys(editedFields).length === 0 ? (
                <div className="rounded-md border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
                  No extracted fields yet. Click <strong>Extract with AI</strong> to run the
                  pipeline.
                </div>
              ) : (
                <div className="space-y-3 max-h-[38vh] overflow-auto pr-1">
                  {Object.entries(editedFields).map(([key, val]) => {
                    const trace = tracesByField.get(key);
                    return (
                      <div key={key} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <label className="font-medium text-slate-700 font-mono">{key}</label>
                          <div className="flex items-center gap-1.5">
                            {trace?.is_corrected && (
                              <span className="text-[10px] font-medium text-emerald-700">
                                edited
                              </span>
                            )}
                            {trace?.confidence !== null && trace?.confidence !== undefined && (
                              <span className="text-[10px] text-slate-500">
                                {Math.round(trace.confidence * 100)}%
                              </span>
                            )}
                          </div>
                        </div>
                        <input
                          value={val}
                          onChange={(e) =>
                            setEditedFields((prev) => ({ ...prev, [key]: e.target.value }))
                          }
                          placeholder="null"
                          className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                        />
                        {trace?.source_snippet && (
                          <div className="text-[10px] text-slate-400 truncate" title={trace.source_snippet}>
                            p.{trace.page_number ?? "?"}: “{trace.source_snippet}”
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Review / Verification Note
                </label>
                <textarea
                  rows={2}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Optional audit note..."
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs"
                />
              </div>

              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy}
                  onClick={() => saveMutation.mutate()}
                >
                  <Save className="h-4 w-4" />
                  Save Corrections
                </Button>
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() => verifyMutation.mutate()}
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Verify Document
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  disabled={busy}
                  onClick={() => rejectMutation.mutate()}
                >
                  <XCircle className="h-4 w-4" />
                  Reject
                </Button>
              </div>
            </CardContent>
          </Card>

          {ext && ext.line_items.length > 0 && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Extracted Line Items</CardTitle>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">Description</th>
                      <th className="py-2 pr-3">Qty</th>
                      <th className="py-2 pr-3">Rate</th>
                      <th className="py-2 text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {ext.line_items.map((item, idx) => (
                      <tr key={idx}>
                        <td className="py-2 pr-3 font-medium text-navy-900">{item.description}</td>
                        <td className="py-2 pr-3">
                          {item.quantity} {item.unit || ""}
                        </td>
                        <td className="py-2 pr-3">{item.unit_price}</td>
                        <td className="py-2 text-right font-medium">{item.line_total}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          )}

          {ext && ext.history.length > 0 && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Extraction History</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {ext.history.map((job) => (
                  <div
                    key={job.id}
                    className="flex items-center justify-between rounded border border-slate-200 bg-slate-50 px-3 py-2"
                  >
                    <div>
                      <span className="font-mono font-medium">{job.extraction_method || job.provider}</span>
                      <span className="ml-2 text-slate-500">{formatDate(job.created_at)}</span>
                    </div>
                    <Badge variant={job.status === "failed" ? "critical" : job.status === "verified" ? "success" : "default"}>
                      {job.status}
                    </Badge>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
