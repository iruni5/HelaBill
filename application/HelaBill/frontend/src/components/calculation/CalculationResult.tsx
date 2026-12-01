import { useTranslation } from "react-i18next";
import type { Calculation } from "@/api/types";
import { ProvenanceLabel } from "@/design-system/Badge";
import { KpiValue } from "@/design-system/KpiValue";
import { currencySymbol, formatMoneyNumber } from "@/lib/format";
import { currentLang } from "@/i18n";
import { CalculationTable } from "./CalculationTable";
import { TariffVersionsList, UnverifiedTariffNotice, WarningsList } from "./CalculationNotices";

interface CalculationResultProps {
  calculation: Calculation;
  /** Show the big total above the table (calculator); off when the page shows it already. */
  showKpi?: boolean;
  stickyTotal?: boolean;
}

/** Engine result with provenance labels, notices, itemised table and tariff source. */
export function CalculationResult({
  calculation,
  showKpi = true,
  stickyTotal,
}: CalculationResultProps) {
  const { t } = useTranslation();
  const lang = currentLang();
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-2">
        <ProvenanceLabel kind="calculated">{t("provenance.calculated")}</ProvenanceLabel>
        {calculation.is_estimate ? (
          <ProvenanceLabel kind="estimate">{t("provenance.estimate")}</ProvenanceLabel>
        ) : null}
      </div>
      {showKpi ? (
        <KpiValue
          prefix={currencySymbol(lang)}
          value={formatMoneyNumber(calculation.total)}
          accent
          label={`${t("breakdown.total")}: ${currencySymbol(lang)} ${formatMoneyNumber(calculation.total)}`}
        />
      ) : null}
      <UnverifiedTariffNotice calculation={calculation} />
      <CalculationTable calculation={calculation} stickyTotal={stickyTotal} />
      <WarningsList warnings={calculation.warnings} />
      <div>
        <h3 className="t-small mb-2 font-medium text-text-2">{t("breakdown.tariffVersion")}</h3>
        <TariffVersionsList calculation={calculation} />
        <p translate="no" className="t-caption mt-2 text-text-3">
          {t("breakdown.engine", { version: calculation.engine_version })}
        </p>
      </div>
    </div>
  );
}
