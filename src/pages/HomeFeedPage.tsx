import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Loader2, PlusSquare, Sparkles, UserPlus } from "lucide-react";
import { apiClient, type SocialPostCategory } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { BusinessStoryList } from "@/components/social/BusinessStoryList";
import { CreatePostModal } from "@/components/social/CreatePostModal";
import { FeedPostCard } from "@/components/social/FeedPostCard";
import { Button } from "@/components/ui/button";

type FeedTab = "for_you" | "following" | "industries" | "products" | "updates";

const FEED_TABS: { key: FeedTab; label: string }[] = [
  { key: "for_you", label: "For You" },
  { key: "following", label: "Following" },
  { key: "industries", label: "Industries" },
  { key: "products", label: "Products" },
  { key: "updates", label: "Updates" },
];

export function HomeFeedPage() {
  const { session, activeOrganization } = useAuth();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<FeedTab>("for_you");
  const [createOpen, setCreateOpen] = useState(false);

  const feedQuery = useQuery({
    queryKey: ["social-feed", orgId, tab],
    queryFn: () => apiClient.getSocialFeed(token, { tab }, orgId),
    enabled: Boolean(token && orgId),
  });

  const storiesQuery = useQuery({
    queryKey: ["social-stories", orgId],
    queryFn: () => apiClient.listStories(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const suggestedQuery = useQuery({
    queryKey: ["network-suggested", orgId],
    queryFn: () => apiClient.discoverBusinesses(token, {}, orgId),
    enabled: Boolean(token && orgId),
  });

  const industriesQuery = useQuery({
    queryKey: ["network-industries", orgId],
    queryFn: () => apiClient.listIndustries(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const invalidateFeed = () => {
    void queryClient.invalidateQueries({ queryKey: ["social-feed", orgId] });
    void queryClient.invalidateQueries({ queryKey: ["social-stories", orgId] });
  };

  const likeMutation = useMutation({
    mutationFn: (postId: string) => apiClient.togglePostLike(token, postId, orgId),
    onSuccess: invalidateFeed,
  });

  const saveMutation = useMutation({
    mutationFn: (postId: string) => apiClient.togglePostSave(token, postId, orgId),
    onSuccess: invalidateFeed,
  });

  const deleteMutation = useMutation({
    mutationFn: (postId: string) => apiClient.deleteSocialPost(token, postId, orgId),
    onSuccess: invalidateFeed,
  });

  const connectMutation = useMutation({
    mutationFn: (recipientOrgId: string) =>
      apiClient.sendConnection(
        token,
        { recipient_org_id: recipientOrgId, relationship_tag: "partner" },
        orgId
      ),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["network-suggested", orgId] }),
  });

  async function handlePublish(payload: {
    category: SocialPostCategory;
    caption: string;
    hashtags: string[];
    location?: string;
    industry?: string;
    visibility: "public" | "connections";
    media_urls: string[];
  }) {
    await apiClient.createSocialPost(token, payload, orgId);
    invalidateFeed();
  }

  async function handleComment(postId: string, content: string) {
    await apiClient.addPostComment(token, postId, content, orgId);
    invalidateFeed();
  }

  const posts = feedQuery.data ?? [];
  const stories = storiesQuery.data ?? [];
  const suggested = (suggestedQuery.data ?? []).slice(0, 5);
  const topIndustries = (industriesQuery.data ?? []).slice(0, 6);

  return (
    <div className="mx-auto flex max-w-6xl justify-center gap-8">
      {/* Center Social Feed Column */}
      <div className="w-full max-w-[680px] space-y-5">
        <BusinessStoryList stories={stories} onAddStory={() => setCreateOpen(true)} />

        {/* Feed Tabs & Create Action */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 shadow-sm">
          <div className="no-scrollbar flex items-center gap-1 overflow-x-auto">
            {FEED_TABS.map((ft) => (
              <button
                type="button"
                key={ft.key}
                onClick={() => setTab(ft.key)}
                className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                  tab === ft.key
                    ? "bg-navy-900 text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {ft.label}
              </button>
            ))}
          </div>

          <Button
            size="sm"
            onClick={() => setCreateOpen(true)}
            className="bg-ig-gradient border-0 text-white hover:opacity-90"
          >
            <PlusSquare className="h-4 w-4" />
            Create Post
          </Button>
        </div>

        {/* Feed Content */}
        {feedQuery.isLoading ? (
          <div className="flex items-center justify-center py-16 text-sm text-slate-500">
            <Loader2 className="mr-2 h-5 w-5 animate-spin text-[#E1306C]" />
            Loading business feed...
          </div>
        ) : feedQuery.error ? (
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-800">
            {(feedQuery.error as Error).message}
          </div>
        ) : posts.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center shadow-sm">
            <Sparkles className="mx-auto h-8 w-8 text-[#E1306C]" />
            <h3 className="mt-3 text-base font-semibold text-navy-900">
              Your industrial feed is ready
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-slate-500">
              No posts have been published yet in this view. Share your products, factory floor
              updates, or business announcements to start connecting with industries.
            </p>
            <Button
              size="sm"
              onClick={() => setCreateOpen(true)}
              className="mt-4 bg-ig-gradient border-0 text-white hover:opacity-90"
            >
              Publish First Post
            </Button>
          </div>
        ) : (
          <div className="space-y-5">
            {posts.map((post) => (
              <FeedPostCard
                key={post.id}
                post={post}
                currentOrgId={orgId}
                onToggleLike={(id) => likeMutation.mutate(id)}
                onToggleSave={(id) => saveMutation.mutate(id)}
                onComment={handleComment}
                onDelete={(id) => deleteMutation.mutate(id)}
              />
            ))}
          </div>
        )}
      </div>

      {/* Right Discovery Sidebar (Desktop XL) */}
      <aside className="hidden w-80 shrink-0 space-y-5 xl:block">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Suggested Businesses
            </h3>
            <Link to="/network" className="text-xs font-semibold text-[#2563EB] hover:underline">
              See all
            </Link>
          </div>

          <div className="mt-3 space-y-3">
            {suggested.length === 0 ? (
              <p className="text-xs text-slate-400">
                Complete your{" "}
                <Link to="/organization/profile" className="underline text-emerald-700">
                  organization profile
                </Link>{" "}
                to connect with more businesses.
              </p>
            ) : (
              suggested.map((biz) => (
                <div key={biz.organization_id} className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-navy-900">
                      {biz.company_name}
                    </div>
                    <div className="truncate text-[11px] text-slate-500">
                      {biz.industry || "Business"}
                    </div>
                  </div>
                  {biz.connection_status ? (
                    <span className="text-[11px] font-medium capitalize text-emerald-700">
                      {biz.connection_status}
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => connectMutation.mutate(biz.organization_id)}
                      className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold text-[#2563EB] hover:bg-blue-50"
                    >
                      <UserPlus className="h-3.5 w-3.5" />
                      Connect
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Trending Industries
          </h3>
          <div className="mt-3 space-y-2">
            {topIndustries.map((ind) => (
              <Link
                key={ind.name}
                to="/network"
                className="flex items-center justify-between rounded-lg px-2 py-1.5 text-xs text-slate-700 hover:bg-slate-50"
              >
                <span className="flex items-center gap-2">
                  <Building2 className="h-3.5 w-3.5 text-emerald-600" />
                  {ind.name}
                </span>
                <span className="text-[11px] text-slate-400">{ind.business_count}</span>
              </Link>
            ))}
          </div>
        </div>
      </aside>

      <CreatePostModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onPublish={handlePublish}
      />
    </div>
  );
}
