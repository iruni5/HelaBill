import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { AuthContext } from "@/features/auth/context";
import { RequireAuth } from "@/app/guards";
import { BottomTabBar } from "@/app/shell/Navigation";
import { LanguageSwitcher } from "@/app/shell/LanguageSwitcher";
import i18n, { setLanguage } from "@/i18n";
import { fakeAuth, jsonResponse, mockFetch, renderWithProviders } from "../utils";

afterEach(async () => {
  vi.unstubAllGlobals();
  await setLanguage("en");
});

const me = {
  id: "u1",
  email: "a@example.com",
  display_name: null,
  preferred_language: "en",
  is_admin: false,
  premises: [],
};

describe("Bottom tab bar", () => {
  it.each([
    ["/dashboard", "Home"],
    ["/bills/abc", "Bills"],
    ["/assistant/c1", "Assistant"],
    ["/analytics", "More"],
  ])("marks the right tab on %s", (route, label) => {
    renderWithProviders(<BottomTabBar />, { route });
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    expect(within(nav).getByRole("link", { name: label })).toHaveAttribute("aria-current", "page");
  });

  it("has the accent Upload action in the centre with an accessible name", () => {
    renderWithProviders(<BottomTabBar />, { route: "/dashboard" });
    const links = within(screen.getByRole("navigation")).getAllByRole("link");
    expect(links.map((l) => l.textContent)).toEqual([
      "Home",
      "Bills",
      "Upload",
      "Assistant",
      "More",
    ]);
    expect(links[2]).toHaveAttribute("href", "/upload");
  });
});

describe("Protected routes", () => {
  it("redirects signed-out users to login", () => {
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <AuthContext.Provider value={fakeAuth({ user: null, session: null })}>
          <MemoryRouter initialEntries={["/dashboard"]}>
            <Routes>
              <Route element={<RequireAuth />}>
                <Route path="/dashboard" element={<p>Secret</p>} />
              </Route>
              <Route path="/login" element={<p>Login page</p>} />
            </Routes>
          </MemoryRouter>
        </AuthContext.Provider>
      </QueryClientProvider>,
    );
    expect(screen.getByText("Login page")).toBeInTheDocument();
    expect(screen.queryByText("Secret")).not.toBeInTheDocument();
  });

  it("renders the app shell with a dev-mode badge for signed-in users", async () => {
    mockFetch({ "GET /api/v1/me": jsonResponse(me) });
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <AuthContext.Provider value={fakeAuth()}>
          <MemoryRouter initialEntries={["/dashboard"]}>
            <Routes>
              <Route element={<RequireAuth />}>
                <Route path="/dashboard" element={<p>Dashboard content</p>} />
              </Route>
            </Routes>
          </MemoryRouter>
        </AuthContext.Provider>
      </QueryClientProvider>,
    );
    expect(screen.getByText("Dashboard content")).toBeInTheDocument();
    expect(screen.getAllByRole("navigation", { name: "Main navigation" }).length).toBe(2); // side + bottom
    expect(screen.getAllByText("Development mode — local auth").length).toBeGreaterThan(0);
  });
});

describe("Language switcher", () => {
  it("switches language, updates <html lang> and saves to the profile", async () => {
    const fetchMock = mockFetch({
      "PATCH /api/v1/me": jsonResponse({ ...me, preferred_language: "si" }),
    });
    renderWithProviders(<LanguageSwitcher />);
    await userEvent.click(screen.getByRole("button", { name: "සිංහල" }));
    await waitFor(() => expect(i18n.language).toBe("si"));
    expect(document.documentElement.lang).toBe("si");
    const call = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH");
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ preferred_language: "si" });
  });
});
