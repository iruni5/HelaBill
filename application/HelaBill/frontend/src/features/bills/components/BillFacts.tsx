import { useState } from "react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ExternalLink } from "lucide-react";
import type { BillDetail } from "@/api/types";
import { Button } from "@/design-system/Button";
import { Card, CardHeader } from "@/design-system/Card";
import { errorMessage } from "@/api/errors";
import { currentLang } from "@/i18n";
import { formatDate, formatPeriod, formatUnitsNumber } from "@/lib/format";
import { getFileUrl } from "@/features/review/api";

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-border py-2.5 last:border-0">
      <dt className="text-text-2">{label}</dt>
      <dd translate="no" className="tabular text-right text-text-1">
        {children}
      </dd>
    </div>
  );
}

/** Period, readings, units and source — the "from your bill" facts. */
export function BillFacts({ detail }: { detail: BillDetail }) {
  const { t } = useTranslation();
  const lang = currentLang();
  const { bill, document } = detail;
  const [fileError, setFileError] = useState<string | null>(null);

  async function openOriginal() {
    if (!document) return;
    setFileError(null);
    try {
      const { url } = await getFileUrl(document.id);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (error) {
      setFileError(errorMessage(t, error));
    }
  }

  return (
    <Card aria-labelledby="bill-facts">
      <CardHeader titleId="bill-facts" title={t("bill.details")} />
      <dl>
        <Fact label={t("bill.period")}>
          {formatPeriod(bill.period_start, bill.period_end, lang)}
        </Fact>
        <Fact label={t("bill.days")}>{bill.days}</Fact>
        {bill.prev_reading !== null && bill.curr_reading !== null ? (
          <Fact label={t("bill.readings")}>
            {bill.prev_reading} → {bill.curr_reading}
            {bill.meter_rollover ? (
              <span className="t-small block text-warn">{t("bill.rollover")}</span>
            ) : null}
          </Fact>
        ) : null}
        <Fact label={t("bill.units")}>{formatUnitsNumber(bill.units_kwh)} kWh</Fact>
        <Fact label={t("bill.tariffCategory")}>{bill.tariff_category}</Fact>
        {bill.due_date ? (
          <Fact label={t("bill.dueDate")}>{formatDate(bill.due_date, lang)}</Fact>
        ) : null}
        <Fact label={t("bill.source")}>
          <span translate="yes">{t(`bill.sources.${bill.source}`)}</span>
        </Fact>
      </dl>
      {document ? (
        <div className="mt-3">
          <Button
            variant="ghost"
            icon={<ExternalLink size={16} aria-hidden />}
            onClick={() => void openOriginal()}
          >
            {t("bill.original")}: {document.filename}
          </Button>
          {fileError ? (
            <p role="alert" className="t-small text-danger">
              {fileError}
            </p>
          ) : null}
        </div>
      ) : null}
    </Card>
  );
}
