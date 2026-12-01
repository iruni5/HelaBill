import { useTranslation } from "react-i18next";
import type { ConsumptionPoint } from "@/api/types";
import { Card, CardHeader } from "@/design-system/Card";
import { BarSeriesChart } from "@/design-system/charts";
import { ArrowLink } from "@/design-system/IconButton";
import { Skeleton } from "@/design-system/Skeleton";
import { currentLang } from "@/i18n";
import { plotNumber, shortPeriodLabel } from "@/lib/chartData";
import { formatUnitsNumber } from "@/lib/format";

/** 6-bill mini chart: grey bars, latest bill in the accent colour. */
export function TrendCard({
  points,
  loading,
}: {
  points: ConsumptionPoint[] | undefined;
  loading: boolean;
}) {
  const { t } = useTranslation();
  const lang = currentLang();
  const recent = (points ?? []).slice(-6);
  const data = recent.map((p, i) => ({
    key: p.bill_id,
    label: shortPeriodLabel(p, lang),
    value: plotNumber(p.units_kwh),
    highlight: i === recent.length - 1,
    // Units come from confirmed bills, so they are never hatched; `is_estimate` describes
    // the money calculation (draft tariff / unverified rule), not the consumption.
  }));
  const latest = recent.at(-1);
  const max = recent.reduce((m, p) => Math.max(m, plotNumber(p.units_kwh)), 0);

  return (
    <Card aria-labelledby="trend-title" className="lg:col-span-5">
      <CardHeader
        titleId="trend-title"
        title={t("dashboard.trendTitle")}
        sublabel={t("dashboard.trendSub", { count: recent.length })}
        action={<ArrowLink to="/analytics" label={t("dashboard.openAnalytics")} />}
      />
      {loading ? (
        <Skeleton className="h-[160px] w-full" />
      ) : (
        <BarSeriesChart
          data={data}
          height={160}
          summary={t("analytics.chartSummary", {
            count: recent.length,
            latest: latest ? formatUnitsNumber(latest.units_kwh) : "—",
            max: String(max),
          })}
        />
      )}
    </Card>
  );
}
