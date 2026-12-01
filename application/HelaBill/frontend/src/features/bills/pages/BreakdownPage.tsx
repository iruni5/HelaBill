import { useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { MessageCircle } from "lucide-react";
import { ButtonLink } from "@/design-system/Button";
import { Card } from "@/design-system/Card";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { CalculationResult } from "@/components/calculation/CalculationResult";
import { currentLang } from "@/i18n";
import { formatPeriod } from "@/lib/format";
import { useBill } from "../hooks";

/** Explain the amount line by line (§8 calculation breakdown screen). */
export default function BreakdownPage() {
  const { t } = useTranslation();
  const { billId } = useParams();
  const bill = useBill(billId);
  const backTo = `/bills/${billId ?? ""}`;

  return (
    <div className="mx-auto w-full max-w-3xl">
      <PageHeader
        light={t("breakdown.titleLight")}
        bold={t("breakdown.titleBold")}
        backTo={backTo}
        sub={
          bill.data
            ? formatPeriod(bill.data.bill.period_start, bill.data.bill.period_end, currentLang())
            : undefined
        }
        actions={
          <ButtonLink
            to={`/assistant?bill=${billId ?? ""}`}
            variant="secondary"
            icon={<MessageCircle size={18} aria-hidden />}
          >
            {t("bill.askWhy")}
          </ButtonLink>
        }
      />
      {bill.isPending ? (
        <LoadingRegion label={t("app.loading")}>
          <SkeletonCard lines={6} />
        </LoadingRegion>
      ) : bill.isError ? (
        <ErrorState
          title={t("errors.loadFailed")}
          message={errorMessage(t, bill.error)}
          onRetry={() => void bill.refetch()}
          retryLabel={t("common.retry")}
        />
      ) : (
        <Card>
          <CalculationResult calculation={bill.data.calculation} stickyTotal />
        </Card>
      )}
    </div>
  );
}
