import { useEffect, useRef } from "react";
import { Outlet } from "react-router";
import { useTranslation } from "react-i18next";
import { isLang, setLanguage } from "@/i18n";
import { useMe } from "@/features/settings/hooks";
import { BottomTabBar, SideNav } from "./Navigation";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { Logo } from "./Logo";
import { DevModeBadge } from "./DevModeBadge";
import { SkipLink } from "./SkipLink";

/** Adopt the profile's saved language once per session. */
function useProfileLanguage() {
  const { i18n } = useTranslation();
  const { data } = useMe();
  const applied = useRef(false);
  useEffect(() => {
    if (!data || applied.current) return;
    applied.current = true;
    if (isLang(data.preferred_language) && data.preferred_language !== i18n.language) {
      void setLanguage(data.preferred_language);
    }
  }, [data, i18n]);
}

/** Signed-in layout: bottom bar (phone), rail (tablet), sidebar (desktop). */
export function AppShell() {
  useProfileLanguage();
  return (
    <div className="min-h-dvh">
      <SkipLink />
      <SideNav />
      <header className="sticky top-0 z-20 flex items-center justify-between gap-2 border-b border-border bg-bg-0/90 px-4 py-2 backdrop-blur-[var(--panel-blur)] md:pl-[calc(var(--rail-w)+16px)] lg:hidden">
        <Logo to="/dashboard" />
        <div className="flex items-center gap-2">
          <span className="hidden sm:inline-flex">
            <DevModeBadge />
          </span>
          <LanguageSwitcher />
        </div>
      </header>
      <main
        id="main"
        tabIndex={-1}
        className="safe-bottom mx-auto w-full max-w-[var(--content-max)] px-4 pt-4 md:pb-10 md:pl-[calc(var(--rail-w)+24px)] md:pr-6 lg:pt-8 lg:pl-[calc(var(--sidebar-w)+32px)] lg:pr-8"
      >
        <div className="mb-3 sm:hidden">
          <DevModeBadge />
        </div>
        <Outlet />
      </main>
      <BottomTabBar />
    </div>
  );
}
