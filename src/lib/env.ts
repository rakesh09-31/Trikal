const rawApiBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();

export const env = {
  apiBaseUrl: (rawApiBaseUrl && rawApiBaseUrl.length > 0
    ? rawApiBaseUrl
    : "http://localhost:8000/api/v1"
  ).replace(/\/+$/, ""),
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
