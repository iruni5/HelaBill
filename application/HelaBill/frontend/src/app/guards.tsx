import type { ReactNode } from "react";
import { Navigate, Outlet, useLocation } from "react-router";
import { useTranslation } from "react-i18next";
import { useAuth } from "@/features/auth/context";
import { AppShell } from "./shell/AppShell";
import { PublicShell } from "./shell/PublicShell";

function Booting() {
  const { t } = useTranslation();
  return (
    <div role="status" className="flex min-h-dvh items-center justify-center text-text-2">
      {t("app.loading")}
    </div>
  );
}

/** Protected routes: signed-out users go to /login and come back afterwards. */
export function RequireAuth() {
  const { ready, user } = useAuth();
  const location = useLocation();
  if (!ready) return <Booting />;
  if (!user)
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <AppShell />;
}

/** Auth screens: signed-in users skip straight to the dashboard (except password reset). */
export function GuestOnly({ children }: { children?: ReactNode }) {
  const { ready, user } = useAuth();
  if (!ready) return <Booting />;
  if (user) return <Navigate to="/dashboard" replace />;
  return children ?? <Outlet />;
}

/** Public tools (calculator, knowledge, about) use the app shell when signed in. */
export function AdaptiveShell() {
  const { ready, user } = useAuth();
  if (!ready) return <Booting />;
  return user ? <AppShell /> : <PublicShell />;
}
