import { useTranslation } from "react-i18next";
import { MessageCircle, Upload } from "lucide-react";
import { ProvenanceLabel } from "@/design-system/Badge";
import { ButtonLink } from "@/design-system/Button";
import { Card } from "@/design-system/Card";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { EmptyState, ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { FlagsList } from "@/features/analytics/components/FlagsList";
import { LatestBillCard } from "../components/LatestBillCard";
import { TrendCard } from "../components/TrendCard";
import { useDashboard } from "../hooks";

export default function DashboardPage() {
  const { t } = useTranslation();
  const { summary, consumption } = useDashboard();

  const header = (
    <PageHeader
      light={t("dashboard.titleLight")}
      bold={t("dashboard.titleBold")}
      actions={
        summary.data?.has_demo_data ? (
          <ProvenanceLabel kind="demo">{t("app.demoData")}</ProvenanceLabel>
        ) : undefined
      }
    />
  );

  if (summary.isPending) {
    return (
      <>
        {header}
        <LoadingRegion label={t("app.loading")}>
          <div className="grid gap-4 lg:grid-cols-2">
            <SkeletonCard lines={3} />
            <SkeletonCard lines={4} kpi={false} />
          </div>
        </LoadingRegion>
      </>
    );
  }

  if (summary.isError) {
    return (
      <>
        {header}
        <ErrorState
          title={t("errors.loadFailed")}
          message={errorMessage(t, summary.error)}
          onRetry={() => void summary.refetch()}
          retryLabel={t("common.retry")}
        />
      </>
    );
  }

  const data = summary.data;
  if (data.bill_count === 0 || !data.latest_bill) {
    return (
      <>
        {header}
        <Card>
          <EmptyState
            message={t("dashboard.emptyMessage")}
            action={
              <div className="flex flex-wrap justify-center gap-3">
                <ButtonLink to="/upload" icon={<Upload size={18} aria-hidden />}>
                  {t("dashboard.uploadCta")}
                </ButtonLink>
                <ButtonLink to="/bills/new" variant="secondary">
                  {t("dashboard.manualCta")}
                </ButtonLink>
              </div>
            }
          />
        </Card>
      </>
    );
  }

  return (
    <>
      {header}
      <div className="grid gap-4 lg:grid-cols-12">
        <LatestBillCard summary={data} />
        <TrendCard points={consumption.data?.points} loading={consumption.isPending} />
      </div>
      <div className="mt-4 flex flex-wrap gap-3">
        <ButtonLink to="/upload" icon={<Upload size={18} aria-hidden />}>
          {t("dashboard.uploadCta")}
        </ButtonLink>
        <ButtonLink
          to="/assistant"
          variant="secondary"
          icon={<MessageCircle size={18} aria-hidden />}
        >
          {t("dashboard.askCta")}
        </ButtonLink>
      </div>
      {data.flags.length > 0 ? (
        <div className="mt-6">
          <FlagsList flags={data.flags} />
        </div>
      ) : null}
    </>
  );
}
