import { useTranslation } from "react-i18next";
import type { Calculation, LineItem } from "@/api/types";
import { currentLang } from "@/i18n";
import { formatDate, formatLKR, formatUnitsNumber, fractionToPercent } from "@/lib/format";
import { lineLabel } from "./labels";

function RateCell({ item }: { item: LineItem }) {
  const lang = currentLang();
  if (item.rate === null) return null;
  if (item.kind === "levy") return <>{fractionToPercent(item.rate)}%</>;
  if (item.kind === "energy") return <>{formatLKR(item.rate, { lang })}</>;
  return <>{formatLKR(item.rate, { lang })}</>;
}

function Row({ item }: { item: LineItem }) {
  const { t } = useTranslation();
  const lang = currentLang();
  return (
    <tr className="border-b border-border last:border-0">
      <th scope="row" className="py-2.5 pr-2 text-left font-normal text-text-1">
        {lineLabel(t, item)}
        {item.kind === "energy" && item.units ? (
          // Phone: show "units × rate" under the label instead of separate columns.
          <span translate="no" className="t-small block text-text-2 sm:hidden">
            {formatUnitsNumber(item.units)} × {formatLKR(item.rate, { lang })}
          </span>
        ) : null}
      </th>
      <td
        translate="no"
        className="tabular hidden py-2.5 pr-2 text-right text-text-2 sm:table-cell"
      >
        {item.units ? formatUnitsNumber(item.units) : ""}
      </td>
      <td
        translate="no"
        className="tabular hidden py-2.5 pr-2 text-right text-text-2 sm:table-cell"
      >
        <RateCell item={item} />
      </td>
      <td translate="no" className="tabular py-2.5 text-right text-text-1">
        {formatLKR(item.amount, { lang })}
      </td>
    </tr>
  );
}

/** Block table (units × rate = amount), fixed charge, levies and total (§8 breakdown screen). */
export function CalculationTable({
  calculation,
  stickyTotal = false,
}: {
  calculation: Calculation;
  stickyTotal?: boolean;
}) {
  const { t } = useTranslation();
  const lang = currentLang();
  const multiSegment = calculation.segments.length > 1;

  return (
    <div>
      {calculation.segments.map((segment) => {
        const items = calculation.line_items.filter((li) => li.segment === segment.index);
        return (
          <table key={segment.index} className="w-full border-collapse text-[15px]">
            {multiSegment ? (
              <caption className="t-small pt-3 pb-1 text-left text-text-2">
                <span translate="no">
                  {t("breakdown.segment", {
                    start: formatDate(segment.start, lang),
                    end: formatDate(segment.end, lang),
                    days: segment.days,
                    version: segment.tariff_version_id,
                  })}
                </span>
              </caption>
            ) : (
              <caption className="sr-only">{t("breakdown.titleBold")}</caption>
            )}
            <thead>
              <tr className="t-caption border-b border-border text-text-3 uppercase">
                <th scope="col" className="py-2 text-left font-medium">
                  {t("breakdown.colItem")}
                </th>
                <th scope="col" className="hidden py-2 text-right font-medium sm:table-cell">
                  {t("breakdown.colUnits")}
                </th>
                <th scope="col" className="hidden py-2 text-right font-medium sm:table-cell">
                  {t("breakdown.colRate")}
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  {t("breakdown.colAmount")}
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((item, i) => (
                <Row key={`${item.label_key}-${i}`} item={item} />
              ))}
            </tbody>
          </table>
        );
      })}
      <dl className="mt-3 flex flex-col gap-1 border-t border-border pt-3 text-text-2">
        <div className="flex justify-between">
          <dt>{t("breakdown.energy")}</dt>
          <dd translate="no" className="tabular">
            {formatLKR(calculation.energy_total, { lang })}
          </dd>
        </div>
        <div className="flex justify-between">
          <dt>{t("breakdown.fixed")}</dt>
          <dd translate="no" className="tabular">
            {formatLKR(calculation.fixed_total, { lang })}
          </dd>
        </div>
        <div className="flex justify-between">
          <dt>{t("breakdown.levies")}</dt>
          <dd translate="no" className="tabular">
            {formatLKR(calculation.levy_total, { lang })}
          </dd>
        </div>
      </dl>
      <div
        className={
          stickyTotal
            ? "sticky bottom-[calc(var(--bottom-bar-h)+env(safe-area-inset-bottom,0px))] -mx-4 mt-3 border-t border-border bg-panel-solid px-4 py-3 md:static md:mx-0 md:bg-transparent md:px-0"
            : "mt-3 border-t border-border pt-3"
        }
      >
        <div className="flex items-baseline justify-between">
          <span className="font-medium text-text-1">{t("breakdown.total")}</span>
          <span translate="no" className="tabular t-h2 text-accent-text">
            {formatLKR(calculation.total, { lang })}
          </span>
        </div>
      </div>
    </div>
  );
}
