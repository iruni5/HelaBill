/**
 * Public build-time configuration. Only these three values may reach the browser
 * (CLAUDE.md rule 7); never add secret keys here.
 */
function clean(value: string | undefined): string {
  return (value ?? "").trim().replace(/\/+$/, "");
}

export const env = {
  apiBaseUrl: clean(import.meta.env.VITE_API_BASE_URL) || "http://localhost:8000",
  supabaseUrl: clean(import.meta.env.VITE_SUPABASE_URL),
  supabasePublishableKey: (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ?? "").trim(),
} as const;

export const authMode: "supabase" | "local" =
  env.supabaseUrl && env.supabasePublishableKey ? "supabase" : "local";
