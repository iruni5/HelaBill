import { useSearchParams } from "react-router";
import { useTranslation } from "react-i18next";
import { Info } from "lucide-react";
import type { BillSummary } from "@/api/types";
import { ButtonLink } from "@/design-system/Button";
import { Card, CardHeader } from "@/design-system/Card";
import { Badge, ProvenanceLabel } from "@/design-system/Badge";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { EmptyState, ErrorState, Notice } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { currentLang } from "@/i18n";
import { formatKwh, formatLKR, formatPercent, formatPeriod } from "@/lib/format";
import { useCompare } from "../hooks";

function Column({ title, bill }: { title: string; bill: BillSummary }) {
  const { t } = useTranslation();
  const lang = currentLang();
  return (
    <Card>
      <CardHeader
        title={title}
        sublabel={
          <span translate="no">{formatPeriod(bill.period_start, bill.period_end, lang)}</span>
        }
      />
      {bill.is_estimate ? (
        <ProvenanceLabel kind="estimate">{t("provenance.estimate")}</ProvenanceLabel>
      ) : null}
      <dl className="mt-2">
        {[
          [t("compare.units"), formatKwh(bill.units_kwh)],
          [t("compare.total"), formatLKR(bill.calculated_total, { lang })],
          [t("compare.dailyAvg"), formatKwh(bill.daily_avg_kwh)],
          [t("compare.costPerUnit"), formatLKR(bill.cost_per_kwh, { lang })],
          [t("compare.days"), String(bill.days)],
        ].map(([label, value]) => (
          <div
            key={label}
            className="flex justify-between border-b border-border py-2 last:border-0"
          >
            <dt className="text-text-2">{label}</dt>
            <dd translate="no" className="tabular text-text-1">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

/** Side-by-side comparison; deltas are computed by the API (later minus earlier). */
export default function ComparePage() {
  const { t } = useTranslation();
  const lang = currentLang();
  const [params] = useSearchParams();
  const a = params.get("a");
  const b = params.get("b");
  const compare = useCompare(a, b);
  const header = (
    <PageHeader light={t("compare.titleLight")} bold={t("compare.titleBold")} backTo="/bills" />
  );

  if (!a || !b) {
    return (
      <>
        {header}
        <EmptyState
          message={t("compare.needTwo")}
          action={<ButtonLink to="/bills">{t("nav.bills")}</ButtonLink>}
        />
      </>
    );
  }
  if (compare.isPending) {
    return (
      <>
        {header}
        <LoadingRegion label={t("app.loading")}>
          <div className="grid gap-4 md:grid-cols-2">
            <SkeletonCard kpi={false} lines={5} />
            <SkeletonCard kpi={false} lines={5} />
          </div>
        </LoadingRegion>
      </>
    );
  }
  if (compare.isError) {
    return (
      <>
        {header}
        <ErrorState
          title={t("errors.loadFailed")}
          message={errorMessage(t, compare.error)}
          onRetry={() => void compare.refetch()}
          retryLabel={t("common.retry")}
        />
      </>
    );
  }

  const { deltas, explanation_keys: keys } = compare.data;
  const chips = [
    [t("compare.units"), formatKwh(deltas.units, true), formatPercent(deltas.units_pct, true)],
    [
      t("compare.total"),
      formatLKR(deltas.total, { lang, signed: true }),
      formatPercent(deltas.total_pct, true),
    ],
    [t("compare.dailyAvg"), formatKwh(deltas.daily_avg, true), ""],
    [t("compare.costPerUnit"), formatLKR(deltas.cost_per_unit, { lang, signed: true }), ""],
  ];

  return (
    <>
      {header}
      {compare.data.different_premises ? (
        <div className="mb-4">
          <Notice tone="warn">{t("compare.differentPremises")}</Notice>
        </div>
      ) : null}
      <Card className="mb-4" aria-labelledby="compare-change">
        <CardHeader titleId="compare-change" title={t("compare.change")} />
        <ul className="flex flex-wrap gap-2">
          {chips.map(([label, value, pct]) => (
            <li key={label}>
              <Badge tone="neutral" className="text-sm">
                {label}:{" "}
                <span translate="no">
                  {value}
                  {pct ? ` (${pct})` : ""}
                </span>
              </Badge>
            </li>
          ))}
        </ul>
        {keys.length > 0 ? (
          <ul className="mt-4 flex flex-col gap-2">
            {keys.map((key) => (
              <li key={key} className="t-small flex gap-2 text-text-2">
                <Info size={16} className="mt-0.5 shrink-0" aria-hidden />
                {t(`compare.explanations.${key}`, { defaultValue: key })}
              </li>
            ))}
          </ul>
        ) : null}
      </Card>
      <div className="grid gap-4 md:grid-cols-2">
        <Column title={t("compare.older")} bill={compare.data.a} />
        <Column title={t("compare.newer")} bill={compare.data.b} />
      </div>
    </>
  );
}
