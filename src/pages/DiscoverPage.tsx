import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Compass, Heart, Loader2, MessageCircle, Search } from "lucide-react";
import { apiClient } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Badge } from "@/components/ui/badge";

export function DiscoverPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [search, setSearch] = useState("");

  const postsQuery = useQuery({
    queryKey: ["social-discover", orgId, search],
    queryFn: () =>
      apiClient.getSocialFeed(token, { tab: "for_you", search: search.trim() || undefined }, orgId),
    enabled: Boolean(token && orgId),
  });

  const posts = postsQuery.data ?? [];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Discover</h2>
          <p className="text-sm text-slate-500">
            Explore industrial products, factory showcases, and business updates.
          </p>
        </div>

        <div className="relative w-full max-w-sm">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search posts, industries, hashtags..."
            className="w-full rounded-xl border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
          />
        </div>
      </div>

      {postsQuery.isLoading ? (
        <div className="flex items-center justify-center py-16 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-[#E1306C]" />
          Loading explore grid...
        </div>
      ) : posts.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white py-16 text-center">
          <Compass className="mx-auto h-8 w-8 text-slate-400" />
          <p className="mt-2 text-sm font-medium text-navy-900">No posts found</p>
          <p className="mt-1 text-xs text-slate-500">
            Published business posts and product showcases will appear in this grid.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3">
          {posts.map((post) => (
            <div
              key={post.id}
              className="group relative aspect-square overflow-hidden rounded-xl border border-slate-200 bg-navy-900 shadow-sm"
            >
              {post.media_urls.length > 0 ? (
                <img
                  src={post.media_urls[0]}
                  alt={post.caption.slice(0, 80)}
                  loading="lazy"
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                />
              ) : (
                <div className="flex h-full flex-col justify-between p-4 text-white">
                  <Badge variant="navy" className="w-fit border-white/20 text-[10px] capitalize">
                    {post.category.replace(/_/g, " ")}
                  </Badge>
                  <p className="line-clamp-4 text-sm font-medium leading-relaxed">
                    {post.caption}
                  </p>
                  <div className="text-xs text-slate-300">{post.company_name}</div>
                </div>
              )}

              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/55 opacity-0 transition-opacity group-hover:opacity-100">
                <div className="flex items-center gap-4 text-sm font-semibold text-white">
                  <span className="flex items-center gap-1">
                    <Heart className="h-4 w-4 fill-white" />
                    {post.likes_count}
                  </span>
                  <span className="flex items-center gap-1">
                    <MessageCircle className="h-4 w-4 fill-white" />
                    {post.comments_count}
                  </span>
                </div>
                <span className="text-xs text-white/90">{post.company_name}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
