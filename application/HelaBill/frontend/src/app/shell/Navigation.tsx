import { Link, NavLink, useLocation } from "react-router";
import { useTranslation } from "react-i18next";
import { LogOut } from "lucide-react";
import { cn } from "@/design-system/cn";
import { useAuth } from "@/features/auth/context";
import { BOTTOM_NAV, SIDE_NAV, activeTab } from "./nav";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { Logo } from "./Logo";
import { DevModeBadge } from "./DevModeBadge";

/** Phone (< 768 px): fixed bottom tab bar with the accent Upload button in the centre. */
export function BottomTabBar() {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const current = activeTab(pathname);
  return (
    <nav
      aria-label={t("nav.main")}
      className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-bg-1/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-[var(--panel-blur)] md:hidden"
    >
      <ul className="mx-auto flex h-[var(--bottom-bar-h)] max-w-lg items-center justify-around px-2">
        {BOTTOM_NAV.map(({ to, labelKey, icon: Icon, accent }) => {
          const active = current === to;
          return (
            <li key={to}>
              <Link
                to={to}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex min-h-11 min-w-14 flex-col items-center justify-center gap-0.5 rounded-icon px-2 text-[11px] font-medium",
                  accent ? "text-text-1" : active ? "text-text-1" : "text-text-2",
                )}
              >
                <span
                  className={cn(
                    "flex items-center justify-center",
                    accent && "h-10 w-10 rounded-icon bg-accent text-white",
                  )}
                >
                  <Icon size={accent ? 20 : 22} aria-hidden />
                </span>
                <span className={accent ? "sr-only" : undefined}>{t(labelKey)}</span>
                {active && !accent ? (
                  <span aria-hidden className="h-1 w-1 rounded-full bg-accent" />
                ) : null}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** Tablet rail (768–1023 px) and desktop sidebar (≥ 1024 px, 248 px wide). */
export function SideNav() {
  const { t } = useTranslation();
  const { signOut } = useAuth();
  return (
    <nav
      aria-label={t("nav.main")}
      className="fixed inset-y-0 left-0 z-30 hidden w-[var(--rail-w)] flex-col border-r border-border bg-bg-1 md:flex lg:w-[var(--sidebar-w)]"
    >
      <div className="hidden px-5 pt-5 pb-4 lg:block">
        <Logo to="/dashboard" />
      </div>
      <ul className="flex flex-1 flex-col gap-1 overflow-y-auto px-2 pt-4 lg:px-3 lg:pt-0">
        {SIDE_NAV.map(({ to, labelKey, icon: Icon, accent }) => (
          <li key={to}>
            <NavLink
              to={to}
              className={({ isActive }) =>
                cn(
                  "transition-std flex min-h-11 flex-col items-center justify-center gap-1 rounded-control px-2 py-2 text-[11px] font-medium transition-colors lg:flex-row lg:justify-start lg:gap-3 lg:px-3 lg:text-sm",
                  isActive ? "bg-panel-strong text-text-1" : "text-text-2 hover:text-text-1",
                )
              }
            >
              <Icon size={20} aria-hidden className={accent ? "text-accent" : undefined} />
              <span>{t(labelKey)}</span>
            </NavLink>
          </li>
        ))}
      </ul>
      <div className="flex flex-col items-center gap-3 border-t border-border p-3 lg:items-stretch">
        <div className="hidden lg:block">
          <DevModeBadge />
        </div>
        <LanguageSwitcher className="hidden lg:flex" />
        <button
          type="button"
          onClick={() => void signOut()}
          className="flex min-h-11 items-center justify-center gap-2 rounded-control px-3 text-sm text-text-2 hover:text-text-1 lg:justify-start"
          aria-label={t("nav.signOut")}
        >
          <LogOut size={18} aria-hidden />
          <span className="hidden lg:inline">{t("nav.signOut")}</span>
        </button>
      </div>
    </nav>
  );
}
