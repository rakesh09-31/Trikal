import { useState, type FormEvent } from "react";
import {
  BadgeCheck,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Heart,
  MessageCircle,
  Send,
  Share2,
  Trash2,
} from "lucide-react";
import type { SocialPost } from "@/lib/api";
import { Badge } from "@/components/ui/badge";

interface FeedPostCardProps {
  post: SocialPost;
  currentOrgId?: string;
  onToggleLike: (postId: string) => void;
  onToggleSave: (postId: string) => void;
  onComment: (postId: string, content: string) => Promise<void>;
  onDelete?: (postId: string) => void;
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("") || "TX";
}

function timeAgo(iso: string | null): string {
  if (!iso) return "";
  const diffSec = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (diffSec < 60) return "just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return `${Math.floor(diffSec / 86400)}d ago`;
}

export function FeedPostCard({
  post,
  currentOrgId,
  onToggleLike,
  onToggleSave,
  onComment,
  onDelete,
}: FeedPostCardProps) {
  const [slide, setSlide] = useState(0);
  const [commentText, setCommentText] = useState("");
  const [isCommenting, setIsCommenting] = useState(false);
  const [copied, setCopied] = useState(false);

  const media = post.media_urls ?? [];
  const hasMultiple = media.length > 1;
  const isOwnOrg = currentOrgId === post.organization_id;

  async function submitComment(e: FormEvent) {
    e.preventDefault();
    const text = commentText.trim();
    if (!text || isCommenting) return;
    setIsCommenting(true);
    try {
      await onComment(post.id, text);
      setCommentText("");
    } finally {
      setIsCommenting(false);
    }
  }

  function handleShare() {
    void navigator.clipboard?.writeText(`${window.location.origin}/?post=${post.id}`);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  return (
    <article className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition-shadow hover:shadow-md">
      {/* Header */}
      <div className="flex items-center justify-between gap-3 px-4 py-3">
        <div className="flex min-w-0 items-center gap-3">
          <div className="bg-ig-gradient rounded-full p-[2px]">
            <div className="flex h-10 w-10 items-center justify-center rounded-full border-2 border-white bg-navy-900 text-xs font-bold text-white">
              {initials(post.company_name)}
            </div>
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1">
              <span className="truncate text-sm font-semibold text-navy-900">
                {post.company_name}
              </span>
              {post.verification_status === "verified" && (
                <BadgeCheck className="h-4 w-4 shrink-0 text-emerald-500" />
              )}
            </div>
            <div className="truncate text-[11px] text-slate-500">
              {[post.industry, post.location, timeAgo(post.created_at)].filter(Boolean).join(" • ")}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Badge variant="default" className="capitalize text-[10px]">
            {post.category.replace(/_/g, " ")}
          </Badge>
          {isOwnOrg && onDelete && (
            <button
              type="button"
              onClick={() => onDelete(post.id)}
              className="rounded-full p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
              title="Delete post"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Media Carousel */}
      {media.length > 0 && (
        <div className="relative aspect-[4/3] w-full bg-slate-100">
          <img
            src={media[slide]}
            alt={post.caption.slice(0, 80)}
            loading="lazy"
            className="h-full w-full object-cover"
          />
          {hasMultiple && (
            <>
              <button
                type="button"
                onClick={() => setSlide((s) => (s - 1 + media.length) % media.length)}
                className="absolute left-3 top-1/2 -translate-y-1/2 rounded-full bg-black/50 p-1.5 text-white hover:bg-black/70"
                aria-label="Previous image"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setSlide((s) => (s + 1) % media.length)}
                className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full bg-black/50 p-1.5 text-white hover:bg-black/70"
                aria-label="Next image"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
              <div className="absolute bottom-3 left-1/2 flex -translate-x-1/2 gap-1.5">
                {media.map((_, i) => (
                  <span
                    key={i}
                    className={`h-1.5 rounded-full transition-all ${
                      i === slide ? "w-4 bg-white" : "w-1.5 bg-white/60"
                    }`}
                  />
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center justify-between px-4 pt-3 pb-1">
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => onToggleLike(post.id)}
            className="flex items-center gap-1.5 text-sm transition-transform active:scale-90"
            aria-label="Like post"
          >
            <Heart
              className={`h-5 w-5 ${
                post.liked_by_me ? "fill-[#E1306C] text-[#E1306C]" : "text-navy-900 hover:text-[#E1306C]"
              }`}
            />
          </button>
          <span className="flex items-center gap-1.5 text-sm text-navy-900">
            <MessageCircle className="h-5 w-5" />
          </span>
          <button
            type="button"
            onClick={handleShare}
            className="flex items-center gap-1 text-navy-900 hover:text-emerald-600"
            aria-label="Share post"
          >
            <Share2 className="h-5 w-5" />
            {copied && <span className="text-[11px] font-medium text-emerald-600">Copied</span>}
          </button>
        </div>

        <button
          type="button"
          onClick={() => onToggleSave(post.id)}
          aria-label="Save post"
          className="transition-transform active:scale-90"
        >
          <Bookmark
            className={`h-5 w-5 ${
              post.saved_by_me ? "fill-navy-900 text-navy-900" : "text-navy-900 hover:text-emerald-600"
            }`}
          />
        </button>
      </div>

      {/* Body */}
      <div className="space-y-2 px-4 pb-3 text-sm">
        <div className="text-xs font-semibold text-navy-900">
          {post.likes_count} {post.likes_count === 1 ? "like" : "likes"}
          {post.comments_count > 0 && (
            <span className="ml-3 font-normal text-slate-500">
              {post.comments_count} {post.comments_count === 1 ? "comment" : "comments"}
            </span>
          )}
        </div>

        <p className="leading-relaxed text-slate-800">
          <span className="mr-1.5 font-semibold text-navy-900">{post.company_name}</span>
          {post.caption}
        </p>

        {post.hashtags.length > 0 && (
          <div className="flex flex-wrap gap-1.5 text-xs font-medium text-[#2563EB]">
            {post.hashtags.map((tag) => (
              <span key={tag}>#{tag}</span>
            ))}
          </div>
        )}

        {post.recent_comments.length > 0 && (
          <div className="space-y-1 border-t border-slate-100 pt-2 text-xs">
            {post.recent_comments.map((cm) => (
              <div key={cm.id} className="text-slate-700">
                <span className="mr-1.5 font-semibold text-navy-900">{cm.company_name}</span>
                {cm.content}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Comment Input */}
      <form
        onSubmit={submitComment}
        className="flex items-center gap-2 border-t border-slate-100 px-4 py-2.5"
      >
        <input
          value={commentText}
          onChange={(e) => setCommentText(e.target.value)}
          placeholder="Add a comment..."
          className="flex-1 bg-transparent text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none"
        />
        <button
          type="submit"
          disabled={!commentText.trim() || isCommenting}
          className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600 hover:text-emerald-700 disabled:text-slate-300"
        >
          <Send className="h-3.5 w-3.5" />
          Post
        </button>
      </form>
    </article>
  );
}
