import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Upload } from "lucide-react";
import { ButtonLink } from "@/design-system/Button";
import { Card, CardHeader } from "@/design-system/Card";
import { BarSeriesChart, DivergingBarChart } from "@/design-system/charts";
import { KpiValue } from "@/design-system/KpiValue";
import { PillTabs } from "@/design-system/PillTabs";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { EmptyState, ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { currentLang } from "@/i18n";
import { dailyChangePct, plotNumber, shortPeriodLabel } from "@/lib/chartData";
import { currencySymbol, formatMoneyNumber, formatPercent, formatUnitsNumber } from "@/lib/format";
import { ConsumptionTable } from "../components/ConsumptionTable";
import type { ConsumptionRow } from "../components/ConsumptionTable";
import { FlagsList } from "../components/FlagsList";
import { useConsumption, useSummary } from "../hooks";

type Range = "6" | "12" | "all";

export default function AnalyticsPage() {
  const { t } = useTranslation();
  const lang = currentLang();
  const [range, setRange] = useState<Range>("6");
  const [showTable, setShowTable] = useState(false);
  const summary = useSummary();
  const consumption = useConsumption();
  const header = <PageHeader light={t("analytics.titleLight")} bold={t("analytics.titleBold")} />;

  if (summary.isPending || consumption.isPending) {
    return (
      <>
        {header}
        <LoadingRegion label={t("app.loading")}>
          <div className="grid gap-4 lg:grid-cols-2">
            <SkeletonCard />
            <SkeletonCard />
          </div>
        </LoadingRegion>
      </>
    );
  }
  const error = summary.error ?? consumption.error;
  if (error) {
    return (
      <>
        {header}
        <ErrorState
          title={t("errors.loadFailed")}
          message={errorMessage(t, error)}
          onRetry={() => {
            void summary.refetch();
            void consumption.refetch();
          }}
          retryLabel={t("common.retry")}
        />
      </>
    );
  }

  const all = consumption.data?.points ?? [];
  if (all.length < 2) {
    return (
      <>
        {header}
        <Card>
          <EmptyState
            message={t("analytics.needMore", { count: all.length })}
            action={
              <ButtonLink to="/upload" icon={<Upload size={18} aria-hidden />}>
                {t("dashboard.uploadCta")}
              </ButtonLink>
            }
          />
        </Card>
      </>
    );
  }

  const points = range === "all" ? all : all.slice(-Number(range));
  const rows: ConsumptionRow[] = points.map((point, i) => {
    const previous = i > 0 ? points[i - 1] : all[all.indexOf(point) - 1];
    return {
      point,
      changePct: previous ? dailyChangePct(previous.daily_avg, point.daily_avg) : null,
    };
  });
  const last = points.length - 1;
  const bars = points.map((p, i) => ({
    key: p.bill_id,
    label: shortPeriodLabel(p, lang),
    value: plotNumber(p.units_kwh),
    // Consumption comes from confirmed bills and is never an estimate; `is_estimate` is about
    // the money calculation, so units bars are not hatched.
    highlight: i === last,
  }));
  const changeBars = rows
    .filter((r) => r.changePct !== null)
    .map((r) => ({
      key: r.point.bill_id,
      label: shortPeriodLabel(r.point, lang),
      value: plotNumber(r.changePct),
      highlight: r.point === points[last],
    }));
  const max = Math.max(...bars.map((b) => b.value));
  const s = summary.data;

  return (
    <>
      {header}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <PillTabs
          label={t("analytics.range")}
          value={range}
          onChange={setRange}
          tabs={[
            { value: "6", label: t("analytics.range6") },
            { value: "12", label: t("analytics.range12") },
            { value: "all", label: t("analytics.rangeAll") },
          ]}
        />
        <button
          type="button"
          className="t-small min-h-11 text-text-2 underline"
          aria-expanded={showTable}
          onClick={() => setShowTable((v) => !v)}
        >
          {showTable ? t("common.hideTable") : t("common.showTable")}
        </button>
      </div>
      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-8" aria-labelledby="consumption-title">
          <CardHeader
            titleId="consumption-title"
            title={t("analytics.consumption")}
            sublabel={t("analytics.consumptionSub")}
          />
          <BarSeriesChart
            data={bars}
            height={220}
            summary={t("analytics.chartSummary", {
              count: points.length,
              latest: formatUnitsNumber(points[last]?.units_kwh),
              max: String(max),
            })}
          />
        </Card>
        <div className="flex flex-col gap-4 lg:col-span-4">
          <Card>
            <p className="t-small text-text-2">{t("analytics.avgDaily")}</p>
            <KpiValue size="h1" value={formatUnitsNumber(s?.avg_daily_kwh)} unit="kWh" />
          </Card>
          <Card>
            <p className="t-small text-text-2">{t("analytics.costPerKwh")}</p>
            <KpiValue
              size="h1"
              prefix={currencySymbol(lang)}
              value={formatMoneyNumber(s?.avg_cost_per_kwh)}
              unit={t("common.perKwh")}
            />
          </Card>
        </div>
        <Card className="lg:col-span-8" aria-labelledby="change-title">
          <CardHeader
            titleId="change-title"
            title={t("analytics.change")}
            sublabel={t("analytics.changeSub")}
          />
          <DivergingBarChart
            data={changeBars}
            height={180}
            summary={t("analytics.changeSummary", {
              latest: formatPercent(rows[last]?.changePct, true),
            })}
          />
        </Card>
        <Card className="lg:col-span-4" aria-labelledby="flags-title">
          <CardHeader titleId="flags-title" title={t("analytics.flags")} />
          {s && s.flags.length > 0 ? (
            <FlagsList flags={s.flags} />
          ) : (
            <p className="t-small text-text-2">{t("analytics.noFlags")}</p>
          )}
        </Card>
      </div>
      {showTable ? (
        <Card className="mt-4">
          <ConsumptionTable rows={rows} />
        </Card>
      ) : null}
    </>
  );
}
