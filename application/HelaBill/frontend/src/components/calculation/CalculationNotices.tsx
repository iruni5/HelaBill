import { useTranslation } from "react-i18next";
import { AlertTriangle, ExternalLink, ShieldAlert } from "lucide-react";
import type { Calculation } from "@/api/types";
import { Badge } from "@/design-system/Badge";
import { Notice } from "@/design-system/States";
import { formatDate } from "@/lib/format";
import { currentLang } from "@/i18n";
import { warningText } from "./labels";

/** Prominent notice when any tariff version used is a draft (never presented as official). */
export function UnverifiedTariffNotice({ calculation }: { calculation: Calculation }) {
  const { t } = useTranslation();
  if (!calculation.tariff_versions.some((v) => v.status !== "verified")) return null;
  return (
    <Notice
      tone="warn"
      title={t("breakdown.unverifiedTitle")}
      icon={<ShieldAlert size={18} aria-hidden />}
    >
      {t("breakdown.unverifiedBody")}
    </Notice>
  );
}

/** Every warning code explained in words; TARIFF_UNVERIFIED is covered by the notice above. */
export function WarningsList({ warnings }: { warnings: string[] }) {
  const { t } = useTranslation();
  const shown = warnings.filter((w) => w !== "TARIFF_UNVERIFIED");
  if (shown.length === 0) return null;
  return (
    <ul className="flex flex-col gap-2">
      {shown.map((code) => (
        <li key={code} className="t-small flex gap-2 text-text-2">
          <AlertTriangle size={16} className="mt-0.5 shrink-0 text-warn" aria-hidden />
          <span>{warningText(t, code)}</span>
        </li>
      ))}
    </ul>
  );
}

/** Tariff version(s) used, with status and the PUCSL source link. */
export function TariffVersionsList({ calculation }: { calculation: Calculation }) {
  const { t } = useTranslation();
  const lang = currentLang();
  return (
    <ul className="flex flex-col gap-3">
      {calculation.tariff_versions.map((version) => (
        <li key={version.id} className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <span translate="no" className="font-medium text-text-1">
              {version.id}
            </span>
            <Badge tone={version.status === "verified" ? "ok" : "warn"}>
              {t(`breakdown.status.${version.status}`)}
            </Badge>
          </div>
          <span className="t-small text-text-2">
            <span translate="no">
              {formatDate(version.effective_from, lang)}
              {version.effective_to ? ` – ${formatDate(version.effective_to, lang)}` : ""}
            </span>
          </span>
          {version.source.url ? (
            <a
              href={version.source.url}
              target="_blank"
              rel="noreferrer noopener"
              className="t-small inline-flex min-h-11 items-center gap-1 text-accent-text underline"
            >
              {version.source.title}
              {version.source.pages
                ? ` · ${t("breakdown.sourcePages", { pages: version.source.pages })}`
                : ""}
              <ExternalLink size={14} aria-hidden />
            </a>
          ) : null}
        </li>
      ))}
    </ul>
  );
}
