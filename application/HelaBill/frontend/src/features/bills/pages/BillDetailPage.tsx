import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { MessageCircle, Pencil, ReceiptText, Trash2 } from "lucide-react";
import { Button, ButtonLink } from "@/design-system/Button";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { EmptyState, ErrorState } from "@/design-system/States";
import { errorMessage, isApiError } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { UnverifiedTariffNotice, WarningsList } from "@/components/calculation/CalculationNotices";
import { currentLang } from "@/i18n";
import { formatPeriod } from "@/lib/format";
import { BillFacts } from "../components/BillFacts";
import { BillTotals } from "../components/BillTotals";
import { ConfirmDeleteDialog } from "../components/ConfirmDeleteDialog";
import { useBill, useDeleteBill } from "../hooks";

export default function BillDetailPage() {
  const { t } = useTranslation();
  const { billId } = useParams();
  const navigate = useNavigate();
  const bill = useBill(billId);
  const remove = useDeleteBill();
  const [confirming, setConfirming] = useState(false);
  const header = (sub?: string) => (
    <PageHeader light={t("bill.titleLight")} bold={t("bill.titleBold")} sub={sub} backTo="/bills" />
  );

  if (bill.isPending) {
    return (
      <>
        {header()}
        <LoadingRegion label={t("app.loading")}>
          <div className="flex flex-col gap-4">
            <SkeletonCard />
            <SkeletonCard lines={5} kpi={false} />
          </div>
        </LoadingRegion>
      </>
    );
  }
  if (bill.isError) {
    return (
      <>
        {header()}
        {isApiError(bill.error, "NOT_FOUND") ? (
          <EmptyState
            message={t("bill.notFound")}
            action={<ButtonLink to="/bills">{t("nav.bills")}</ButtonLink>}
          />
        ) : (
          <ErrorState
            title={t("errors.loadFailed")}
            message={errorMessage(t, bill.error)}
            onRetry={() => void bill.refetch()}
            retryLabel={t("common.retry")}
          />
        )}
      </>
    );
  }

  const detail = bill.data;
  const id = detail.bill.id;

  return (
    <>
      {header(formatPeriod(detail.bill.period_start, detail.bill.period_end, currentLang()))}
      <div className="flex flex-col gap-4 lg:grid lg:grid-cols-12 lg:items-start">
        <div className="flex flex-col gap-4 lg:col-span-7">
          <BillTotals detail={detail} />
          <UnverifiedTariffNotice calculation={detail.calculation} />
          <WarningsList warnings={detail.calculation.warnings} />
          <div className="flex flex-wrap gap-3">
            <ButtonLink to={`/bills/${id}/breakdown`} icon={<ReceiptText size={18} aria-hidden />}>
              {t("bill.viewBreakdown")}
            </ButtonLink>
            <ButtonLink
              to={`/assistant?bill=${id}`}
              variant="secondary"
              icon={<MessageCircle size={18} aria-hidden />}
            >
              {t("bill.askWhy")}
            </ButtonLink>
          </div>
        </div>
        <div className="flex flex-col gap-4 lg:col-span-5">
          <BillFacts detail={detail} />
          <div className="flex flex-wrap gap-2">
            <ButtonLink
              to={`/bills/${id}/edit`}
              variant="secondary"
              icon={<Pencil size={16} aria-hidden />}
            >
              {t("common.edit")}
            </ButtonLink>
            <Button
              variant="danger"
              icon={<Trash2 size={16} aria-hidden />}
              onClick={() => setConfirming(true)}
            >
              {t("common.delete")}
            </Button>
          </div>
        </div>
      </div>
      <ConfirmDeleteDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t("bills.deleteTitle")}
        body={t("bills.deleteBody")}
        pending={remove.isPending}
        error={remove.isError ? errorMessage(t, remove.error) : null}
        onConfirm={() =>
          remove.mutate(id, { onSuccess: () => navigate("/bills", { replace: true }) })
        }
      />
    </>
  );
}
