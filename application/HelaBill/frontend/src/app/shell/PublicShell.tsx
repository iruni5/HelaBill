import { Outlet } from "react-router";
import { useTranslation } from "react-i18next";
import { ButtonLink } from "@/design-system/Button";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { Logo } from "./Logo";
import { DevModeBadge } from "./DevModeBadge";
import { SkipLink } from "./SkipLink";

/** Signed-out layout for the landing page, auth screens and public tools. */
export function PublicShell() {
  const { t } = useTranslation();
  return (
    <div className="min-h-dvh">
      <SkipLink />
      <header className="sticky top-0 z-20 border-b border-border bg-bg-0/90 backdrop-blur-[var(--panel-blur)]">
        <div className="mx-auto flex max-w-[var(--content-max)] flex-wrap items-center justify-between gap-2 px-4 py-2 lg:px-8">
          <Logo />
          <div className="flex items-center gap-2">
            <span className="hidden md:inline-flex">
              <DevModeBadge />
            </span>
            <LanguageSwitcher />
            <ButtonLink to="/login" variant="ghost" className="hidden sm:inline-flex">
              {t("nav.signIn")}
            </ButtonLink>
          </div>
        </div>
      </header>
      <main
        id="main"
        tabIndex={-1}
        className="mx-auto w-full max-w-[var(--content-max)] px-4 pt-4 pb-16 lg:px-8"
      >
        <Outlet />
      </main>
      <footer className="t-small mx-auto max-w-[var(--content-max)] px-4 pb-10 text-text-3 lg:px-8">
        {t("landing.trust")}
      </footer>
    </div>
  );
}
