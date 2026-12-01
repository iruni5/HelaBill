import { useTranslation } from "react-i18next";
import { AlertTriangle, Info } from "lucide-react";
import type { AnalyticsFlag } from "@/api/types";

/** Analytics flags as words with an icon (colour is never the only signal). */
export function FlagsList({ flags }: { flags: AnalyticsFlag[] }) {
  const { t } = useTranslation();
  return (
    <ul className="flex flex-col gap-2" aria-label={t("analytics.flags")}>
      {flags.map((flag) => (
        <li key={flag.code} className="t-small flex gap-2 text-text-2">
          {flag.severity === "warn" ? (
            <AlertTriangle size={16} className="mt-0.5 shrink-0 text-warn" aria-hidden />
          ) : (
            <Info size={16} className="mt-0.5 shrink-0 text-text-2" aria-hidden />
          )}
          <span>{t(`flags.${flag.code}`, { defaultValue: flag.code, ...flag.params })}</span>
        </li>
      ))}
    </ul>
  );
}
