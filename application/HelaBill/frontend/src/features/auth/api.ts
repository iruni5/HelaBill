import { api } from "@/api/client";
import type { DevAuthResponse, Lang } from "@/api/types";

/** Local development auth endpoints (AUTH_MODE=local only; 404 in Supabase mode). */
export function devLogin(email: string, password: string): Promise<DevAuthResponse> {
  return api<DevAuthResponse>("/api/v1/dev-auth/login", {
    method: "POST",
    body: { email, password },
    auth: false,
  });
}

export function devRegister(input: {
  email: string;
  password: string;
  displayName?: string;
  language?: Lang;
}): Promise<DevAuthResponse> {
  return api<DevAuthResponse>("/api/v1/dev-auth/register", {
    method: "POST",
    body: {
      email: input.email,
      password: input.password,
      display_name: input.displayName || undefined,
      preferred_language: input.language,
    },
    auth: false,
  });
}
