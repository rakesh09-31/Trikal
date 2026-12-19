const PRODUCTION_API_BASE_URL = "https://trikal-nbdn.vercel.app/api/v1";
const DEV_API_BASE_URL = "http://localhost:8000/api/v1";

const rawApiBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();

function resolveApiBaseUrl(): string {
  const fallback = import.meta.env.DEV ? DEV_API_BASE_URL : PRODUCTION_API_BASE_URL;
  const base = (rawApiBaseUrl && rawApiBaseUrl.length > 0 ? rawApiBaseUrl : fallback).replace(/\/+$/, "");

  if (import.meta.env.PROD && /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(base)) {
    return PRODUCTION_API_BASE_URL;
  }

  return base.endsWith("/api/v1") ? base : `${base}/api/v1`;
}

export const env = {
  apiBaseUrl: resolveApiBaseUrl(),
  supabaseUrl: (import.meta.env.VITE_SUPABASE_URL as string | undefined)?.trim() ?? "",
  supabaseAnonKey:
    (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined)?.trim() ||
    (import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined)?.trim() ||
    "",
};

export const isSupabaseConfigured =
  env.supabaseUrl.startsWith("https://") &&
  !env.supabaseUrl.includes("your-project-ref") &&
  env.supabaseAnonKey.length > 0 &&
  !env.supabaseAnonKey.startsWith("your-");
