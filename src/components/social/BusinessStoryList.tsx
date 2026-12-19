import { useState } from "react";
import { ChevronLeft, ChevronRight, Plus, X } from "lucide-react";
import type { SocialStory } from "@/lib/api";

interface BusinessStoryListProps {
  stories: SocialStory[];
  onAddStory?: () => void;
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("") || "TX";
}

export function BusinessStoryList({ stories, onAddStory }: BusinessStoryListProps) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  const active = activeIndex !== null ? stories[activeIndex] : null;

  return (
    <>
      <div className="no-scrollbar flex items-center gap-4 overflow-x-auto rounded-2xl border border-slate-200 bg-white px-4 py-3.5 shadow-sm">
        {onAddStory && (
          <button
            type="button"
            onClick={onAddStory}
            className="flex shrink-0 flex-col items-center gap-1.5 group"
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-full border-2 border-dashed border-slate-300 bg-slate-50 text-slate-500 transition-colors group-hover:border-emerald-500 group-hover:text-emerald-600">
              <Plus className="h-6 w-6" />
            </div>
            <span className="max-w-[72px] truncate text-[11px] font-medium text-slate-600">
              Add update
            </span>
          </button>
        )}

        {stories.length === 0 ? (
          <div className="text-xs text-slate-400">
            No live business stories yet. Share a product or manufacturing update.
          </div>
        ) : (
          stories.map((story, idx) => (
            <button
              type="button"
              key={story.id}
              onClick={() => setActiveIndex(idx)}
              className="flex shrink-0 flex-col items-center gap-1.5 group"
            >
              <div className="bg-ig-gradient rounded-full p-[2.5px] transition-transform group-hover:scale-105">
                <div className="flex h-[58px] w-[58px] items-center justify-center overflow-hidden rounded-full border-2 border-white bg-navy-900 text-sm font-bold text-white">
                  {story.media_url ? (
                    <img
                      src={story.media_url}
                      alt={story.company_name}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    initials(story.company_name)
                  )}
                </div>
              </div>
              <span className="max-w-[72px] truncate text-[11px] font-medium text-navy-900">
                {story.company_name}
              </span>
            </button>
          ))
        )}
      </div>

      {/* Full-Screen Story Viewer */}
      {active && activeIndex !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4">
          <div className="relative flex h-[80vh] w-full max-w-sm flex-col overflow-hidden rounded-2xl bg-navy-900 text-white shadow-2xl">
            <div className="flex items-center gap-2 p-3">
              <div className="h-1 flex-1 overflow-hidden rounded-full bg-white/25">
                <div className="h-full w-full bg-white" />
              </div>
            </div>

            <div className="flex items-center justify-between px-4 pb-3">
              <div>
                <div className="text-sm font-semibold">{active.company_name}</div>
                <div className="text-[11px] text-slate-300 capitalize">
                  {active.story_type.replace(/_/g, " ")}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setActiveIndex(null)}
                className="rounded-full p-1.5 text-white/80 hover:bg-white/10"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="relative flex flex-1 items-center justify-center bg-navy-950 p-6 text-center">
              {active.media_url ? (
                <img
                  src={active.media_url}
                  alt={active.title}
                  className="max-h-full w-full rounded-lg object-contain"
                />
              ) : (
                <p className="text-lg font-semibold leading-snug text-white">{active.title}</p>
              )}

              {activeIndex > 0 && (
                <button
                  type="button"
                  onClick={() => setActiveIndex(activeIndex - 1)}
                  className="absolute left-2 rounded-full bg-black/40 p-1.5 text-white hover:bg-black/60"
                >
                  <ChevronLeft className="h-5 w-5" />
                </button>
              )}
              {activeIndex < stories.length - 1 && (
                <button
                  type="button"
                  onClick={() => setActiveIndex(activeIndex + 1)}
                  className="absolute right-2 rounded-full bg-black/40 p-1.5 text-white hover:bg-black/60"
                >
                  <ChevronRight className="h-5 w-5" />
                </button>
              )}
            </div>

            <div className="p-4 text-xs text-slate-200">{active.title}</div>
          </div>
        </div>
      )}
    </>
  );
}
