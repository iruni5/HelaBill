import type { SupabaseClient } from "@supabase/supabase-js";
import { env } from "./env";

let clientPromise: Promise<SupabaseClient> | null = null;

/**
 * Lazily create the Supabase client. It is used ONLY for authentication (§2): every data
 * read and write goes through the HelaBill API. Loaded on demand so local-auth builds never
 * download supabase-js.
 */
export function getSupabase(): Promise<SupabaseClient> {
  if (!env.supabaseUrl || !env.supabasePublishableKey) {
    return Promise.reject(new Error("Supabase is not configured"));
  }
  clientPromise ??= import("@supabase/supabase-js").then(({ createClient }) =>
    createClient(env.supabaseUrl, env.supabasePublishableKey, {
      auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
    }),
  );
  return clientPromise;
}
