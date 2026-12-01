import type { ReactElement, ReactNode } from "react";
import { render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { vi } from "vitest";
import { AuthContext } from "@/features/auth/context";
import type { AuthContextValue } from "@/features/auth/context";

export function fakeAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return {
    mode: "local",
    ready: true,
    session: {
      accessToken: "test-token",
      user: { id: "u1", email: "a@example.com" },
      expiresAt: null,
    },
    user: { id: "u1", email: "a@example.com" },
    signIn: vi.fn(async () => {}),
    signUp: vi.fn(async () => ({ needsVerification: false })),
    signOut: vi.fn(async () => {}),
    requestPasswordReset: vi.fn(async () => {}),
    updatePassword: vi.fn(async () => {}),
    ...overrides,
  };
}

interface RenderOptions {
  route?: string;
  path?: string;
  auth?: AuthContextValue;
  extraRoutes?: Array<{ path: string; element: ReactNode }>;
}

/** Render with a fresh QueryClient (no retries), a fake auth context and a memory router. */
export function renderWithProviders(ui: ReactElement, options: RenderOptions = {}) {
  const { route = "/", path = "*", auth = fakeAuth(), extraRoutes = [] } = options;
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={auth}>
        <MemoryRouter initialEntries={[route]}>
          <Routes>
            <Route path={path} element={ui} />
            {extraRoutes.map((r) => (
              <Route key={r.path} path={r.path} element={r.element} />
            ))}
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
}

export function jsonResponse(
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

export function errorResponse(
  code: string,
  status: number,
  details: Record<string, unknown> = {},
): Response {
  return jsonResponse(
    { error: { code, message: `server says ${code}`, details, request_id: "req-1" } },
    status,
  );
}

type Handler = (url: URL, init: RequestInit | undefined) => Response | Promise<Response>;

/** Route fetch calls by "METHOD /path" (query ignored). Unmatched calls fail the test loudly. */
export function mockFetch(routes: Record<string, Handler | Response>) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(
      typeof input === "string" ? input : input instanceof URL ? input.href : input.url,
    );
    const key = `${(init?.method ?? "GET").toUpperCase()} ${url.pathname}`;
    const handler = routes[key];
    if (!handler) throw new Error(`Unexpected fetch: ${key}`);
    return handler instanceof Response ? handler.clone() : handler(url, init);
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}
