import { useTranslation } from "react-i18next";
import type { BillDetail } from "@/api/types";
import { ProvenanceLabel } from "@/design-system/Badge";
import { Card } from "@/design-system/Card";
import { KpiValue } from "@/design-system/KpiValue";
import { currentLang } from "@/i18n";
import { currencySymbol, decimalSign, formatMoneyNumber } from "@/lib/format";
import { DifferenceBadge } from "./DifferenceBadge";

/** Printed vs calculated total; the calculated figure is the one that gets the glow (§8). */
export function BillTotals({ detail }: { detail: BillDetail }) {
  const { t } = useTranslation();
  const lang = currentLang();
  const { bill, calculation } = detail;
  const printed = bill.printed_total;
  // The difference is computed by the backend (all money arithmetic stays server-side).
  const difference = detail.summary.difference;
  const symbol = currencySymbol(lang);

  return (
    <Card glow aria-label={t("bill.calculatedTotal")}>
      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <div className="mb-1 flex flex-wrap items-center gap-2">
            <p className="t-small text-text-2">{t("bill.calculatedTotal")}</p>
            <ProvenanceLabel kind="calculated">{t("provenance.calculated")}</ProvenanceLabel>
            {calculation.is_estimate ? (
              <ProvenanceLabel kind="estimate">{t("provenance.estimate")}</ProvenanceLabel>
            ) : null}
          </div>
          <KpiValue prefix={symbol} value={formatMoneyNumber(calculation.total)} accent />
        </div>
        <div>
          <div className="mb-1 flex flex-wrap items-center gap-2">
            <p className="t-small text-text-2">{t("bill.printedTotal")}</p>
            <ProvenanceLabel kind="bill">{t("provenance.bill")}</ProvenanceLabel>
          </div>
          {printed !== null ? (
            <KpiValue prefix={symbol} value={formatMoneyNumber(printed)} size="h1" />
          ) : (
            <p className="t-small mt-2 text-text-3">{t("bill.noPrinted")}</p>
          )}
        </div>
      </div>
      {difference !== null ? (
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-4">
          <span className="t-small text-text-2">{t("bill.difference")}</span>
          <DifferenceBadge difference={difference} />
          {decimalSign(difference) !== 0 ? (
            <p className="t-small w-full text-text-3">{t("bill.differenceExplain")}</p>
          ) : null}
        </div>
      ) : null}
    </Card>
  );
}
