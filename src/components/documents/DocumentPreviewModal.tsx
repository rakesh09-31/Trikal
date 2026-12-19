import { useEffect, useState } from "react";
import { AlertCircle, Download, Loader2, X } from "lucide-react";
import type { DocumentItem } from "@/lib/api";
import { formatDocumentCategory, formatFileSize } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface DocumentPreviewModalProps {
  document: DocumentItem | null;
  signedUrl: string | null;
  isLoading: boolean;
  error: string | null;
  onClose: () => void;
  onDownload: (doc: DocumentItem) => void;
}

function parseCsvRows(text: string): string[][] {
  const rows: string[][] = [];
  const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
  for (const line of lines.slice(0, 100)) {
    const cells: string[] = [];
    let current = "";
    let inQuotes = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (ch === '"') {
        if (inQuotes && line[i + 1] === '"') {
          current += '"';
          i++;
        } else {
          inQuotes = !inQuotes;
        }
      } else if (ch === "," && !inQuotes) {
        cells.push(current.trim());
        current = "";
      } else {
        current += ch;
      }
    }
    cells.push(current.trim());
    rows.push(cells);
  }
  return rows;
}

export function DocumentPreviewModal({
  document,
  signedUrl,
  isLoading,
  error,
  onClose,
  onDownload,
}: DocumentPreviewModalProps) {
  const [csvRows, setCsvRows] = useState<string[][] | null>(null);
  const [csvError, setCsvError] = useState<string | null>(null);
  const [csvLoading, setCsvLoading] = useState(false);

  useEffect(() => {
    setCsvRows(null);
    setCsvError(null);
    if (!document || !signedUrl || document.mime_type !== "text/csv") {
      return;
    }

    let cancelled = false;
    setCsvLoading(true);
    fetch(signedUrl)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status} loading CSV`);
        return res.text();
      })
      .then((text) => {
        if (!cancelled) setCsvRows(parseCsvRows(text));
      })
      .catch((err) => {
        if (!cancelled) setCsvError(err instanceof Error ? err.message : "Failed to parse CSV.");
      })
      .finally(() => {
        if (!cancelled) setCsvLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [document, signedUrl]);

  if (!document) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/70 p-4 backdrop-blur-sm">
      <Card className="flex max-h-[90vh] w-full max-w-4xl flex-col shadow-2xl">
        <CardHeader className="flex flex-row items-center justify-between border-b border-slate-200">
          <div className="min-w-0">
            <CardTitle className="truncate">{document.file_name}</CardTitle>
            <CardDescription>
              {formatDocumentCategory(document.doc_type)} • {formatFileSize(document.file_size_bytes)} •{" "}
              <span className="font-mono">{document.mime_type}</span>
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => onDownload(document)}>
              <Download className="h-4 w-4" />
              Download
            </Button>
            <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close preview">
              <X className="h-4 w-4" />
            </Button>
          </div>
        </CardHeader>

        <CardContent className="flex-1 overflow-auto p-4">
          {isLoading ? (
            <div className="flex h-64 items-center justify-center text-sm text-slate-500">
              <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
              Generating secure signed preview URL...
            </div>
          ) : error ? (
            <div className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-4 text-xs text-red-800">
              <AlertCircle className="h-4 w-4 text-red-600" />
              <span>{error}</span>
            </div>
          ) : !signedUrl ? (
            <div className="py-12 text-center text-sm text-slate-500">
              No preview URL available. Use Download instead.
            </div>
          ) : document.mime_type === "application/pdf" ? (
            <iframe
              src={signedUrl}
              title={document.file_name}
              className="h-[65vh] w-full rounded border border-slate-200 bg-slate-100"
            />
          ) : document.mime_type.startsWith("image/") ? (
            <div className="flex justify-center rounded border border-slate-200 bg-slate-50 p-2">
              <img
                src={signedUrl}
                alt={document.file_name}
                className="max-h-[65vh] w-auto rounded object-contain"
              />
            </div>
          ) : document.mime_type === "text/csv" ? (
            csvLoading ? (
              <div className="flex h-48 items-center justify-center text-sm text-slate-500">
                <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-600" />
                Rendering CSV table...
              </div>
            ) : csvError ? (
              <div className="rounded-md border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800">
                Could not preview CSV inline ({csvError}). Use the Download button above.
              </div>
            ) : csvRows && csvRows.length > 0 ? (
              <div className="overflow-auto rounded border border-slate-200">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-100 text-slate-700">
                    <tr>
                      {csvRows[0].map((header, idx) => (
                        <th key={idx} className="whitespace-nowrap border-b border-slate-200 px-3 py-2 font-semibold">
                          {header || `Column ${idx + 1}`}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {csvRows.slice(1).map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-slate-50">
                        {row.map((cell, cIdx) => (
                          <td key={cIdx} className="whitespace-nowrap px-3 py-1.5 text-slate-700">
                            {cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="py-12 text-center text-sm text-slate-500">CSV file has no rows.</div>
            )
          ) : (
            <div className="py-12 text-center text-sm text-slate-500">
              Preview unavailable for this file type. Use the Download button above.
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
