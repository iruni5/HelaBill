import { useTranslation } from "react-i18next";
import type { ConsumptionPoint } from "@/api/types";
import { currentLang } from "@/i18n";
import { formatLKR, formatPercent, formatPeriod, formatUnitsNumber } from "@/lib/format";

export interface ConsumptionRow {
  point: ConsumptionPoint;
  changePct: string | null;
}

/** Table alternative for the charts (§8 accessibility: every chart has one). */
export function ConsumptionTable({ rows }: { rows: ConsumptionRow[] }) {
  const { t } = useTranslation();
  const lang = currentLang();
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[480px] border-collapse text-sm">
        <thead>
          <tr className="t-caption border-b border-border text-text-3 uppercase">
            <th scope="col" className="py-2 text-left font-medium">
              {t("analytics.colPeriod")}
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              {t("analytics.colUnits")}
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              {t("analytics.colDaily")}
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              {t("analytics.colChange")}
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              {t("analytics.colTotal")}
            </th>
          </tr>
        </thead>
        <tbody translate="no">
          {[...rows].reverse().map(({ point, changePct }) => (
            <tr key={point.bill_id} className="border-b border-border last:border-0">
              <th scope="row" className="py-2 text-left font-normal text-text-1">
                {formatPeriod(point.period_start, point.period_end, lang)}
                {point.is_estimate ? (
                  <span className="t-caption ml-2 text-warn">{t("provenance.estimate")}</span>
                ) : null}
              </th>
              <td className="tabular py-2 text-right">{formatUnitsNumber(point.units_kwh)}</td>
              <td className="tabular py-2 text-right">{formatUnitsNumber(point.daily_avg)}</td>
              <td className="tabular py-2 text-right">
                {changePct ? formatPercent(changePct, true) : "—"}
              </td>
              <td className="tabular py-2 text-right">{formatLKR(point.total, { lang })}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
