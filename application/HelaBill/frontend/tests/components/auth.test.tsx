import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import LoginPage from "@/features/auth/pages/LoginPage";
import RegisterPage from "@/features/auth/pages/RegisterPage";
import ForgotPasswordPage from "@/features/auth/pages/ForgotPasswordPage";
import { AuthError, mapSupabaseError } from "@/features/auth/adapter";
import { fakeAuth, renderWithProviders } from "../utils";

describe("LoginPage", () => {
  it("validates email and password before calling sign-in", async () => {
    const auth = fakeAuth({ user: null, session: null });
    renderWithProviders(<LoginPage />, { auth });
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Required.")).toBeInTheDocument();
    expect(auth.signIn).not.toHaveBeenCalled();
  });

  it("signs in and navigates to the dashboard", async () => {
    const auth = fakeAuth({ user: null, session: null });
    renderWithProviders(<LoginPage />, {
      auth,
      route: "/login",
      path: "/login",
      extraRoutes: [{ path: "/dashboard", element: <p>Dashboard here</p> }],
    });
    await userEvent.type(screen.getByLabelText("Email"), "ama@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "correct horse battery");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(auth.signIn).toHaveBeenCalledWith("ama@example.com", "correct horse battery");
    expect(await screen.findByText("Dashboard here")).toBeInTheDocument();
  });

  it("shows a translated error for wrong credentials", async () => {
    const auth = fakeAuth({
      user: null,
      session: null,
      signIn: vi.fn(async () => Promise.reject(new AuthError("INVALID_CREDENTIALS"))),
    });
    renderWithProviders(<LoginPage />, { auth });
    await userEvent.type(screen.getByLabelText("Email"), "ama@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByText("Email or password is incorrect.")).toBeInTheDocument();
  });

  it("tells the user they are in local development mode", () => {
    renderWithProviders(<LoginPage />, { auth: fakeAuth({ user: null, session: null }) });
    expect(screen.getByText(/Development mode: accounts are stored/)).toBeInTheDocument();
  });
});

describe("RegisterPage", () => {
  it("requires 10+ character passwords that match", async () => {
    const auth = fakeAuth({ user: null, session: null });
    renderWithProviders(<RegisterPage />, { auth });
    await userEvent.type(screen.getByLabelText("Email"), "ama@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "short");
    await userEvent.type(screen.getByLabelText("Confirm password"), "different");
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Use at least 10 characters.")).toBeInTheDocument();
    expect(screen.getByText("The passwords don't match.")).toBeInTheDocument();
    expect(auth.signUp).not.toHaveBeenCalled();
  });

  it("sends a verification notice when Supabase needs email confirmation", async () => {
    const auth = fakeAuth({
      user: null,
      session: null,
      signUp: vi.fn(async () => ({ needsVerification: true })),
    });
    renderWithProviders(<RegisterPage />, {
      auth,
      route: "/register",
      path: "/register",
      extraRoutes: [{ path: "/login", element: <p>Login screen</p> }],
    });
    await userEvent.type(screen.getByLabelText("Email"), "ama@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "a-strong-password");
    await userEvent.type(screen.getByLabelText("Confirm password"), "a-strong-password");
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    await waitFor(() =>
      expect(auth.signUp).toHaveBeenCalledWith(
        expect.objectContaining({ email: "ama@example.com", language: "en" }),
      ),
    );
    expect(await screen.findByText("Login screen")).toBeInTheDocument();
  });
});

describe("ForgotPasswordPage", () => {
  it("explains that reset needs email in development mode", async () => {
    const auth = fakeAuth({
      user: null,
      session: null,
      requestPasswordReset: vi.fn(async () =>
        Promise.reject(new AuthError("RESET_UNSUPPORTED_LOCAL")),
      ),
    });
    renderWithProviders(<ForgotPasswordPage />, { auth });
    await userEvent.type(screen.getByLabelText("Email"), "ama@example.com");
    await userEvent.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(await screen.findByText(/Password reset needs email/)).toBeInTheDocument();
  });
});

describe("mapSupabaseError", () => {
  it("maps Supabase errors to stable codes", () => {
    expect(mapSupabaseError({ code: "invalid_credentials" }).code).toBe("INVALID_CREDENTIALS");
    expect(mapSupabaseError({ message: "Email not confirmed" }).code).toBe("EMAIL_NOT_VERIFIED");
    expect(mapSupabaseError({ status: 429 }).code).toBe("RATE_LIMITED");
    expect(mapSupabaseError({ status: 503 }).code).toBe("AUTH_UNAVAILABLE");
  });
});
