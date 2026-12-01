import { useTranslation } from "react-i18next";
import { cn } from "@/design-system/cn";
import { LANGUAGES, currentLang, setLanguage } from "@/i18n";
import type { Lang } from "@/lib/format";
import { useAuth } from "@/features/auth/context";
import { useUpdateMe } from "@/features/settings/hooks";

/** EN · සිං · தமிழ் switcher; saves the choice to the profile when signed in (§8). */
export function LanguageSwitcher({ className }: { className?: string }) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const updateMe = useUpdateMe();
  const active = currentLang();

  function choose(lang: Lang) {
    if (lang === active) return;
    void setLanguage(lang);
    if (user) updateMe.mutate({ preferred_language: lang });
  }

  return (
    <div
      role="group"
      aria-label={t("lang.label")}
      className={cn("flex rounded-pill bg-panel-strong p-1", className)}
    >
      {LANGUAGES.map((lang) => (
        <button
          key={lang}
          type="button"
          lang={lang}
          aria-pressed={lang === active}
          aria-label={t(`lang.${lang}Full`)}
          onClick={() => choose(lang)}
          className={cn(
            "transition-std min-h-9 min-w-11 rounded-pill px-2.5 text-xs font-medium transition-colors",
            lang === active ? "bg-accent-soft text-text-1" : "text-text-2 hover:text-text-1",
          )}
        >
          {t(`lang.${lang}`)}
        </button>
      ))}
    </div>
  );
}
