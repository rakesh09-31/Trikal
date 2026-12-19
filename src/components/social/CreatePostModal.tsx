import { useState, type FormEvent } from "react";
import { Loader2, X } from "lucide-react";
import type { SocialPostCategory } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const CATEGORIES: { value: SocialPostCategory; label: string }[] = [
  { value: "product_showcase", label: "Product Showcase" },
  { value: "new_product", label: "New Product" },
  { value: "manufacturing_update", label: "Manufacturing Update" },
  { value: "business_announcement", label: "Business Announcement" },
  { value: "industrial_project", label: "Industrial Project" },
  { value: "requirement", label: "Requirement" },
  { value: "achievement", label: "Achievement" },
  { value: "event", label: "Event" },
  { value: "logistics_update", label: "Logistics Update" },
];

interface CreatePostModalProps {
  open: boolean;
  onClose: () => void;
  onPublish: (payload: {
    category: SocialPostCategory;
    caption: string;
    hashtags: string[];
    location?: string;
    industry?: string;
    visibility: "public" | "connections";
    media_urls: string[];
  }) => Promise<void>;
}

export function CreatePostModal({ open, onClose, onPublish }: CreatePostModalProps) {
  const [category, setCategory] = useState<SocialPostCategory>("product_showcase");
  const [caption, setCaption] = useState("");
  const [hashtagsText, setHashtagsText] = useState("");
  const [location, setLocation] = useState("");
  const [industry, setIndustry] = useState("");
  const [mediaUrl, setMediaUrl] = useState("");
  const [visibility, setVisibility] = useState<"public" | "connections">("public");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!caption.trim() || submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      const hashtags = hashtagsText
        .split(/[\s,]+/)
        .map((h) => h.trim().replace(/^#/, ""))
        .filter(Boolean);
      const media_urls = mediaUrl.trim() ? [mediaUrl.trim()] : [];
      await onPublish({
        category,
        caption: caption.trim(),
        hashtags,
        location: location.trim() || undefined,
        industry: industry.trim() || undefined,
        visibility,
        media_urls,
      });
      setCaption("");
      setHashtagsText("");
      setLocation("");
      setIndustry("");
      setMediaUrl("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish post.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/70 p-4 backdrop-blur-sm">
      <Card className="w-full max-w-lg rounded-2xl shadow-2xl">
        <CardHeader className="flex flex-row items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <CardTitle className="text-base">Create Business Post</CardTitle>
            <CardDescription className="text-xs">
              Share products, factory updates, or requirements with your industry network.
            </CardDescription>
          </div>
          <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close">
            <X className="h-4 w-4" />
          </Button>
        </CardHeader>

        <CardContent className="pt-4">
          {error && (
            <div className="mb-3 rounded-md border border-red-200 bg-red-50 p-2.5 text-xs text-red-800">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as SocialPostCategory)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Visibility</label>
                <select
                  value={visibility}
                  onChange={(e) => setVisibility(e.target.value as "public" | "connections")}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
                >
                  <option value="public">Public Network</option>
                  <option value="connections">Connected Businesses</option>
                </select>
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Caption *</label>
              <textarea
                required
                rows={3}
                value={caption}
                onChange={(e) => setCaption(e.target.value)}
                placeholder="Share what your company is building, supplying, or looking for..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Image URL (optional)
              </label>
              <input
                type="url"
                value={mediaUrl}
                onChange={(e) => setMediaUrl(e.target.value)}
                placeholder="https://..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              {mediaUrl.trim() && (
                <div className="mt-2 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
                  <img
                    src={mediaUrl.trim()}
                    alt="Preview"
                    className="max-h-40 w-full object-cover"
                    onError={(e) => {
                      (e.currentTarget as HTMLImageElement).style.display = "none";
                    }}
                  />
                </div>
              )}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Industry</label>
                <input
                  value={industry}
                  onChange={(e) => setIndustry(e.target.value)}
                  placeholder="Manufacturing"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Location</label>
                <input
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="Pune, Maharashtra"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Hashtags</label>
              <input
                value={hashtagsText}
                onChange={(e) => setHashtagsText(e.target.value)}
                placeholder="CNC, PrecisionManufacturing, MSME"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" size="sm" onClick={onClose}>
                Cancel
              </Button>
              <Button
                type="submit"
                size="sm"
                disabled={submitting || !caption.trim()}
                className="bg-ig-gradient border-0 text-white hover:opacity-90"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Publish Post
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
