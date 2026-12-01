import { createContext, useContext } from "react";
import type { AuthSession, AuthUser, SignUpInput } from "./adapter";

export interface AuthContextValue {
  mode: "supabase" | "local";
  ready: boolean;
  session: AuthSession | null;
  user: AuthUser | null;
  signIn(email: string, password: string): Promise<void>;
  signUp(input: SignUpInput): Promise<{ needsVerification: boolean }>;
  signOut(): Promise<void>;
  requestPasswordReset(email: string): Promise<void>;
  updatePassword(password: string): Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>");
  return value;
}
