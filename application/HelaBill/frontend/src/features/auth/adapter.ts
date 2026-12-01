import type { DevAuthResponse, Lang } from "@/api/types";
import { devLogin, devRegister } from "./api";
import { authMode } from "@/lib/env";
import { getSupabase } from "@/lib/supabase";

export interface AuthUser {
  id: string;
  email: string;
}

export interface AuthSession {
  accessToken: string;
  user: AuthUser;
  expiresAt: number | null; // epoch ms
}

/** A sign-in failure with a code that keys translated text (errors.<code>). */
export class AuthError extends Error {
  readonly code: string;
  constructor(code: string, message = code) {
    super(message);
    this.name = "AuthError";
    this.code = code;
  }
}

export interface SignUpInput {
  email: string;
  password: string;
  displayName?: string;
  language?: Lang;
}

export interface AuthAdapter {
  readonly mode: "supabase" | "local";
  getSession(): Promise<AuthSession | null>;
  onChange(listener: (session: AuthSession | null) => void): () => void;
  signIn(email: string, password: string): Promise<void>;
  /** Resolves `needsVerification: true` when the user must confirm their email first. */
  signUp(input: SignUpInput): Promise<{ needsVerification: boolean }>;
  signOut(): Promise<void>;
  requestPasswordReset(email: string): Promise<void>;
  updatePassword(password: string): Promise<void>;
}

// ------------------------------------------------------------------ local (development) mode

const LOCAL_KEY = "helabill.devSession";

function readStoredSession(): AuthSession | null {
  try {
    const raw = window.sessionStorage.getItem(LOCAL_KEY);
    if (!raw) return null;
    const session = JSON.parse(raw) as AuthSession;
    if (session.expiresAt !== null && session.expiresAt <= Date.now()) return null;
    return session;
  } catch {
    return null;
  }
}

function storeSession(session: AuthSession | null) {
  try {
    if (session) window.sessionStorage.setItem(LOCAL_KEY, JSON.stringify(session));
    else window.sessionStorage.removeItem(LOCAL_KEY);
  } catch {
    // sessionStorage unavailable: the session lives in memory only.
  }
}

/**
 * Local development auth (AUTH_MODE=local on the backend). The token is kept in memory and
 * sessionStorage (cleared when the tab closes). Never used when Supabase is configured.
 */
export function createLocalAdapter(): AuthAdapter {
  let current = readStoredSession();
  const listeners = new Set<(session: AuthSession | null) => void>();
  const emit = () => listeners.forEach((listener) => listener(current));

  function accept(response: DevAuthResponse) {
    current = {
      accessToken: response.access_token,
      user: response.user,
      expiresAt: Date.now() + response.expires_in * 1000,
    };
    storeSession(current);
    emit();
  }

  return {
    mode: "local",
    async getSession() {
      if (current && current.expiresAt !== null && current.expiresAt <= Date.now()) {
        current = null;
        storeSession(null);
      }
      return current;
    },
    onChange(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    async signIn(email, password) {
      accept(await devLogin(email, password));
    },
    async signUp({ email, password, displayName, language }) {
      accept(await devRegister({ email, password, displayName, language }));
      return { needsVerification: false };
    },
    async signOut() {
      current = null;
      storeSession(null);
      emit();
    },
    async requestPasswordReset() {
      throw new AuthError("RESET_UNSUPPORTED_LOCAL");
    },
    async updatePassword() {
      throw new AuthError("RESET_UNSUPPORTED_LOCAL");
    },
  };
}

// ------------------------------------------------------------------ Supabase mode

interface SupabaseLikeError {
  message?: string;
  status?: number;
  code?: string;
}

/** Map Supabase Auth errors to our codes; raw messages are never shown to users. */
export function mapSupabaseError(error: SupabaseLikeError): AuthError {
  const message = (error.message ?? "").toLowerCase();
  if (error.code === "email_not_confirmed" || message.includes("not confirmed")) {
    return new AuthError("EMAIL_NOT_VERIFIED");
  }
  if (error.code === "invalid_credentials" || message.includes("invalid login")) {
    return new AuthError("INVALID_CREDENTIALS");
  }
  if (error.code === "user_already_exists" || message.includes("already registered")) {
    return new AuthError("EMAIL_TAKEN");
  }
  if (error.code === "weak_password" || message.includes("password")) {
    return new AuthError("WEAK_PASSWORD");
  }
  if (error.status === 429) return new AuthError("RATE_LIMITED");
  if (error.status && error.status >= 500) return new AuthError("AUTH_UNAVAILABLE");
  return new AuthError("UNKNOWN_ERROR");
}

export function createSupabaseAdapter(): AuthAdapter {
  const origin = typeof window !== "undefined" ? window.location.origin : "";
  return {
    mode: "supabase",
    async getSession() {
      const supabase = await getSupabase();
      const { data } = await supabase.auth.getSession();
      const s = data.session;
      if (!s) return null;
      return {
        accessToken: s.access_token,
        user: { id: s.user.id, email: s.user.email ?? "" },
        expiresAt: s.expires_at ? s.expires_at * 1000 : null,
      };
    },
    onChange(listener) {
      let unsubscribe = () => {};
      void getSupabase().then((supabase) => {
        const { data } = supabase.auth.onAuthStateChange((_event, s) => {
          listener(
            s
              ? {
                  accessToken: s.access_token,
                  user: { id: s.user.id, email: s.user.email ?? "" },
                  expiresAt: s.expires_at ? s.expires_at * 1000 : null,
                }
              : null,
          );
        });
        unsubscribe = () => data.subscription.unsubscribe();
      });
      return () => unsubscribe();
    },
    async signIn(email, password) {
      const supabase = await getSupabase();
      const { error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) throw mapSupabaseError(error);
    },
    async signUp({ email, password, displayName, language }) {
      const supabase = await getSupabase();
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: {
          emailRedirectTo: `${origin}/login?verified=1`,
          data: { display_name: displayName, preferred_language: language },
        },
      });
      if (error) throw mapSupabaseError(error);
      return { needsVerification: !data.session };
    },
    async signOut() {
      const supabase = await getSupabase();
      await supabase.auth.signOut();
    },
    async requestPasswordReset(email) {
      const supabase = await getSupabase();
      const { error } = await supabase.auth.resetPasswordForEmail(email, {
        redirectTo: `${origin}/reset-password`,
      });
      if (error) throw mapSupabaseError(error);
    },
    async updatePassword(password) {
      const supabase = await getSupabase();
      const { error } = await supabase.auth.updateUser({ password });
      if (error) throw mapSupabaseError(error);
    },
  };
}

export function createAuthAdapter(): AuthAdapter {
  return authMode === "supabase" ? createSupabaseAdapter() : createLocalAdapter();
}
