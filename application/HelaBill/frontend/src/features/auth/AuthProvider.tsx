import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { setTokenProvider, setUnauthorizedHandler } from "@/api/client";
import type { AuthAdapter, AuthSession } from "./adapter";
import { AuthContext } from "./context";
import type { AuthContextValue } from "./context";

interface AuthProviderProps {
  adapter: AuthAdapter;
  children: ReactNode;
}

/** Holds the session, wires the API client's token provider and clears caches on sign-out. */
export function AuthProvider({ adapter, children }: AuthProviderProps) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<AuthSession | null>(null);
  const [ready, setReady] = useState(false);
  const adapterRef = useRef(adapter);
  adapterRef.current = adapter;

  useEffect(() => {
    let active = true;
    setTokenProvider(async () => (await adapterRef.current.getSession())?.accessToken ?? null);
    void adapter.getSession().then((initial) => {
      if (!active) return;
      setSession(initial);
      setReady(true);
    });
    const unsubscribe = adapter.onChange((next) => {
      setSession(next);
      if (!next) queryClient.clear();
    });
    setUnauthorizedHandler(() => {
      void adapterRef.current.signOut();
    });
    return () => {
      active = false;
      unsubscribe();
    };
  }, [adapter, queryClient]);

  const value = useMemo<AuthContextValue>(
    () => ({
      mode: adapter.mode,
      ready,
      session,
      user: session?.user ?? null,
      signIn: (email, password) => adapter.signIn(email, password),
      signUp: (input) => adapter.signUp(input),
      signOut: async () => {
        await adapter.signOut();
        setSession(null);
        queryClient.clear();
      },
      requestPasswordReset: (email) => adapter.requestPasswordReset(email),
      updatePassword: (password) => adapter.updatePassword(password),
    }),
    [adapter, ready, session, queryClient],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
