import { useTranslation } from "react-i18next";
import { TrendingDown, TrendingUp } from "lucide-react";
import type { AnalyticsSummary, BillSummary } from "@/api/types";
import { Badge, ProvenanceLabel } from "@/design-system/Badge";
import { Card, CardHeader } from "@/design-system/Card";
import { ArrowLink } from "@/design-system/IconButton";
import { KpiValue } from "@/design-system/KpiValue";
import { currentLang } from "@/i18n";
import {
  currencySymbol,
  decimalSign,
  formatMoneyNumber,
  formatPercent,
  formatPeriod,
  formatUnitsNumber,
} from "@/lib/format";
import { Insight } from "./Insight";

const SOURCE_KEY: Record<BillSummary["source"], string> = {
  upload: "dashboard.sourceUpload",
  manual: "dashboard.sourceManual",
  synthetic: "dashboard.sourceSynthetic",
};

/** Latest bill KPI — the screen's single glow sits behind this figure (§8). */
export function LatestBillCard({ summary }: { summary: AnalyticsSummary }) {
  const { t } = useTranslation();
  const lang = currentLang();
  const bill = summary.latest_bill;
  if (!bill) return null;
  const calculated = bill.calculated_total;
  const shown = calculated ?? bill.printed_total;
  const change = summary.change_vs_previous;
  const unitsSign = change?.units_pct ? decimalSign(change.units_pct) : 0;

  return (
    <Card glow aria-labelledby="latest-bill-title" className="lg:col-span-7">
      <CardHeader
        titleId="latest-bill-title"
        title={t("dashboard.latestBill")}
        sublabel={
          <span>
            {t("dashboard.sublabel", {
              period: formatPeriod(bill.period_start, bill.period_end, lang),
              source: t(SOURCE_KEY[bill.source]),
            })}
          </span>
        }
        action={<ArrowLink to={`/bills/${bill.id}`} label={t("dashboard.openBill")} />}
      />
      <div className="mb-2 flex flex-wrap gap-2">
        {calculated ? (
          <ProvenanceLabel kind="calculated">{t("provenance.calculated")}</ProvenanceLabel>
        ) : (
          <ProvenanceLabel kind="bill">{t("provenance.bill")}</ProvenanceLabel>
        )}
        {bill.is_estimate ? (
          <ProvenanceLabel kind="estimate">{t("provenance.estimate")}</ProvenanceLabel>
        ) : null}
      </div>
      <KpiValue
        prefix={currencySymbol(lang)}
        value={formatMoneyNumber(shown)}
        accent={Boolean(calculated)}
      />
      <div className="mt-4 grid grid-cols-2 gap-4 border-t border-border pt-4">
        <div>
          <p className="t-small text-text-2">{t("dashboard.units")}</p>
          <KpiValue size="h1" value={formatUnitsNumber(bill.units_kwh)} unit="kWh" />
        </div>
        <div>
          <p className="t-small text-text-2">{t("dashboard.vsPrevious")}</p>
          {change?.units_pct ? (
            <Badge
              tone="neutral"
              className="mt-2 text-sm"
              icon={
                unitsSign >= 0 ? (
                  <TrendingUp size={14} aria-hidden />
                ) : (
                  <TrendingDown size={14} aria-hidden />
                )
              }
            >
              <span translate="no">{formatPercent(change.units_pct, true)}</span>
            </Badge>
          ) : (
            <p className="t-small mt-2 text-text-3">{t("dashboard.noPrevious")}</p>
          )}
        </div>
      </div>
      <div className="mt-4">
        <Insight summary={summary} />
      </div>
    </Card>
  );
}
