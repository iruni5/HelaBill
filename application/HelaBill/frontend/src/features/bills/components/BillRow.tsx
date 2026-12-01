import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ChevronRight } from "lucide-react";
import type { BillSummary } from "@/api/types";
import { ProvenanceLabel } from "@/design-system/Badge";
import { currentLang } from "@/i18n";
import { formatLKR, formatPeriod, formatUnitsNumber } from "@/lib/format";
import { DifferenceBadge } from "./DifferenceBadge";

interface BillRowProps {
  bill: BillSummary;
  selectable: boolean;
  selected: boolean;
  onToggle: (id: string) => void;
}

/** Stacked row on phones with the key number on the right (§8 tables pattern). */
export function BillRow({ bill, selectable, selected, onToggle }: BillRowProps) {
  const { t } = useTranslation();
  const lang = currentLang();
  const period = formatPeriod(bill.period_start, bill.period_end, lang);
  return (
    <li className="flex items-center gap-3 border-b border-border py-3 last:border-0">
      {selectable ? (
        <input
          type="checkbox"
          checked={selected}
          onChange={() => onToggle(bill.id)}
          aria-label={t("bills.select", { period })}
          className="h-5 w-5 shrink-0 accent-[var(--accent)]"
        />
      ) : null}
      <Link to={`/bills/${bill.id}`} className="flex min-h-11 min-w-0 flex-1 items-center gap-3">
        <div className="min-w-0 flex-1">
          <p translate="no" className="truncate font-medium text-text-1">
            {period}
          </p>
          <p className="t-small flex flex-wrap items-center gap-x-2 gap-y-1 text-text-2">
            <span translate="no">{formatUnitsNumber(bill.units_kwh)} kWh</span>
            <span aria-hidden>·</span>
            <span translate="no">{t("common.days", { count: bill.days })}</span>
            {bill.source === "synthetic" ? (
              <ProvenanceLabel kind="demo">{t("provenance.demo")}</ProvenanceLabel>
            ) : null}
            {bill.is_estimate ? (
              <ProvenanceLabel kind="estimate">{t("provenance.estimate")}</ProvenanceLabel>
            ) : null}
          </p>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1">
          <span translate="no" className="tabular font-medium text-text-1">
            {formatLKR(bill.calculated_total ?? bill.printed_total, { lang })}
          </span>
          <DifferenceBadge difference={bill.difference} />
        </div>
        <ChevronRight size={18} className="shrink-0 text-text-3" aria-hidden />
      </Link>
    </li>
  );
}
