import { useRef, useState, type DragEvent, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  Loader2,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  apiClient,
  type DocumentCategory,
  type DocumentItem,
} from "@/lib/api";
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
import { DocumentPreviewModal } from "@/components/documents/DocumentPreviewModal";

const ALLOWED_EXTS = [".pdf", ".jpg", ".jpeg", ".png", ".csv"];
const MAX_MB = 20;

export function DocumentsPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<DocumentCategory | "">("");
  const [chainFilter, setChainFilter] = useState(searchParams.get("chainId") ?? "");
  const [page, setPage] = useState(1);

  const [uploadModalOpen, setUploadModalOpen] = useState(
    Boolean(searchParams.get("upload") === "1")
  );
  const [selectedChainId, setSelectedChainId] = useState(searchParams.get("chainId") ?? "");
  const [selectedCategory, setSelectedCategory] = useState<DocumentCategory>("purchase_order");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const chainsQuery = useQuery({
    queryKey: ["chains-options", orgId],
    queryFn: () =>
      apiClient.listChains(token, { include_archived: false, page: 1, page_size: 100 }, orgId),
    enabled: Boolean(token && orgId),
  });

  const docsQuery = useQuery({
    queryKey: ["documents", orgId, search, categoryFilter, chainFilter, page],
    queryFn: () =>
      apiClient.listDocuments(
        token,
        {
          chain_id: chainFilter || undefined,
          category: categoryFilter || undefined,
          search: search.trim() || undefined,
          page,
          page_size: 10,
        },
        orgId
      ),
    enabled: Boolean(token && orgId),
  });

  const deleteMutation = useMutation({
    mutationFn: (docId: string) => apiClient.deleteDocument(token, docId, orgId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
      setBanner({ type: "success", text: "Document deleted from Storage and database." });
    },
    onError: (err: Error) => setBanner({ type: "error", text: err.message }),
  });

  function validatePickedFile(file: File): string | null {
    const lower = file.name.toLowerCase();
    const okExt = ALLOWED_EXTS.some((ext) => lower.endsWith(ext));
    if (!okExt) return "Unsupported format. Allowed: PDF, JPG, JPEG, PNG, CSV.";
    if (file.size === 0) return "File is empty.";
    if (file.size > MAX_MB * 1024 * 1024) return `File exceeds ${MAX_MB} MB limit.`;
    return null;
  }

  function handleFileSelected(file: File | null) {
    setUploadError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const err = validatePickedFile(file);
    if (err) {
      setUploadError(err);
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0] ?? null;
    handleFileSelected(file);
  }

  async function handleUploadSubmit(e: FormEvent) {
    e.preventDefault();
    setUploadError(null);
    if (!selectedChainId) {
      setUploadError("Please select a transaction chain.");
      return;
    }
    if (!selectedFile) {
      setUploadError("Please select a file to upload.");
      return;
    }
    setIsUploading(true);
    setUploadProgress(0);
    try {
      const uploaded = await apiClient.uploadDocument(
        token,
        {
          chain_id: selectedChainId,
          category: selectedCategory,
          file: selectedFile,
        },
        (pct) => setUploadProgress(pct),
        orgId
      );
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
      setUploadModalOpen(false);
      setSelectedFile(null);
      setUploadProgress(0);
      setBanner({
        type: "success",
        text: `Uploaded "${uploaded.file_name}" as ${formatDocumentCategory(uploaded.doc_type)}.`,
      });
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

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
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to generate download link.",
      });
    }
  }

  const chains = chainsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Documents</h2>
          <p className="text-sm text-slate-500">
            Securely upload, preview, and organize evidence files in private Storage.
          </p>
        </div>
        <Button onClick={() => setUploadModalOpen(true)}>
          <Upload className="h-4 w-4" />
          Upload Documents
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
                placeholder="Search by filename or transaction code..."
                className="w-full rounded-md border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-emerald-600 focus:outline-none focus:ring-1 focus:ring-emerald-600"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={categoryFilter}
                onChange={(e) => {
                  setCategoryFilter(e.target.value as DocumentCategory | "");
                  setPage(1);
                }}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700"
              >
                <option value="">All categories</option>
                {DOCUMENT_CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              <select
                value={chainFilter}
                onChange={(e) => {
                  setChainFilter(e.target.value);
                  setPage(1);
                }}
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700"
              >
                <option value="">All transactions</option>
                {chains.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.chain_code} — {c.title}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {docsQuery.isLoading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
              Loading documents...
            </div>
          ) : docsQuery.error ? (
            <div className="rounded-md border border-red-200 bg-red-50 p-4 text-xs text-red-800">
              {(docsQuery.error as Error).message}
            </div>
          ) : !docsQuery.data || docsQuery.data.items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-300 py-12 text-center">
              <FileText className="h-8 w-8 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-navy-900">No documents uploaded yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Upload PDF, JPG, PNG, or CSV evidence files (up to {MAX_MB} MB).
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="py-3 pr-4">File Name</th>
                      <th className="py-3 pr-4">Category</th>
                      <th className="py-3 pr-4">Transaction</th>
                      <th className="py-3 pr-4">Size</th>
                      <th className="py-3 pr-4">Uploaded</th>
                      <th className="py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {docsQuery.data.items.map((doc) => (
                      <tr key={doc.id} className="hover:bg-slate-50/70">
                        <td className="py-3 pr-4">
                          <div className="max-w-xs truncate font-medium text-navy-900">
                            {doc.file_name}
                          </div>
                          <div className="font-mono text-[11px] text-slate-400">
                            {doc.mime_type}
                          </div>
                        </td>
                        <td className="py-3 pr-4">
                          <Badge variant="navy">{formatDocumentCategory(doc.doc_type)}</Badge>
                        </td>
                        <td className="py-3 pr-4 font-mono text-xs text-slate-700">
                          {doc.chain_code ?? "—"}
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-600">
                          {formatFileSize(doc.file_size_bytes)}
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-500">
                          {formatDate(doc.created_at)}
                        </td>
                        <td className="py-3 text-right">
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
                              className="text-red-600 hover:bg-red-50 hover:text-red-700"
                              onClick={() => {
                                if (window.confirm(`Delete "${doc.file_name}" permanently?`)) {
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

              {docsQuery.data.total_pages > 1 && (
                <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <span>
                    Page {docsQuery.data.page} of {docsQuery.data.total_pages} (
                    {docsQuery.data.total} total)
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
                      disabled={page >= docsQuery.data.total_pages}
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

      {uploadModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-lg shadow-xl">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Upload Evidence Document</CardTitle>
                <CardDescription>
                  Allowed: PDF, JPG, JPEG, PNG, CSV • Max {MAX_MB} MB
                </CardDescription>
              </div>
              <Button variant="ghost" size="icon" onClick={() => setUploadModalOpen(false)}>
                <X className="h-4 w-4" />
              </Button>
            </CardHeader>
            <CardContent>
              {uploadError && (
                <div className="mb-4 flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                  <span>{uploadError}</span>
                </div>
              )}

              <form onSubmit={handleUploadSubmit} className="space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Transaction *
                  </label>
                  <select
                    required
                    value={selectedChainId}
                    onChange={(e) => setSelectedChainId(e.target.value)}
                    disabled={isUploading}
                    className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Select transaction...</option>
                    {chains.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.chain_code} — {c.title}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Document Category *
                  </label>
                  <select
                    required
                    value={selectedCategory}
                    onChange={(e) => setSelectedCategory(e.target.value as DocumentCategory)}
                    disabled={isUploading}
                    className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {DOCUMENT_CATEGORY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragActive(true);
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={handleDrop}
                  onClick={() => fileInputRef.current?.click()}
                  className={`cursor-pointer rounded-lg border-2 border-dashed p-6 text-center transition-colors ${
                    dragActive
                      ? "border-emerald-500 bg-emerald-50"
                      : "border-slate-300 bg-slate-50 hover:border-slate-400"
                  }`}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,.jpg,.jpeg,.png,.csv"
                    className="hidden"
                    onChange={(e) => handleFileSelected(e.target.files?.[0] ?? null)}
                  />
                  <Upload className="mx-auto h-7 w-7 text-slate-400" />
                  {selectedFile ? (
                    <div className="mt-2">
                      <p className="text-sm font-medium text-navy-900">{selectedFile.name}</p>
                      <p className="text-xs text-slate-500">
                        {formatFileSize(selectedFile.size)}
                      </p>
                    </div>
                  ) : (
                    <div className="mt-2">
                      <p className="text-sm font-medium text-navy-900">
                        Drag &amp; drop a file here, or click to browse
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        Stored privately under your organization folder
                      </p>
                    </div>
                  )}
                </div>

                {isUploading && (
                  <div className="space-y-1">
                    <div className="flex justify-between text-xs text-slate-600">
                      <span>Uploading...</span>
                      <span>{uploadProgress}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className="h-full bg-emerald-600 transition-all"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  </div>
                )}

                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    disabled={isUploading}
                    onClick={() => setUploadModalOpen(false)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={isUploading || !selectedFile}>
                    {isUploading && <Loader2 className="h-4 w-4 animate-spin" />}
                    Upload Document
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}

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
