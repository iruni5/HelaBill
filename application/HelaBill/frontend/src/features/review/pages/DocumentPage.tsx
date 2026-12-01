import { Navigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { FileWarning } from "lucide-react";
import { ButtonLink } from "@/design-system/Button";
import { Card } from "@/design-system/Card";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { ProcessingProgress } from "../components/ProcessingProgress";
import { ReviewPanel } from "../components/ReviewPanel";
import { useDocumentStatus, useExtraction } from "../hooks";

/** Processing progress, then the extraction review (§8 processing + review screen). */
export default function DocumentPage() {
  const { t } = useTranslation();
  const { documentId } = useParams();
  const status = useDocumentStatus(documentId);
  const doc = status.data;
  const reviewing = doc?.status === "needs_review";
  const extraction = useExtraction(documentId, reviewing);

  if (doc?.status === "confirmed" && doc.bill_id)
    return <Navigate to={`/bills/${doc.bill_id}`} replace />;

  const processing = !doc || ["uploaded", "queued", "processing"].includes(doc.status);
  const header = reviewing ? (
    <PageHeader
      light={t("review.titleLight")}
      bold={t("review.titleBold")}
      sub={t("review.sub")}
      backTo="/bills"
    />
  ) : (
    <PageHeader
      light={t("review.processingLight")}
      bold={t("review.processingBold")}
      sub={doc?.filename}
      backTo="/upload"
    />
  );

  if (status.isError) {
    return (
      <>
        {header}
        <ErrorState
          title={t("errors.loadFailed")}
          message={errorMessage(t, status.error)}
          onRetry={() => void status.refetch()}
          retryLabel={t("common.retry")}
        />
      </>
    );
  }

  if (status.isPending) {
    return (
      <>
        {header}
        <LoadingRegion label={t("app.loading")}>
          <SkeletonCard lines={3} kpi={false} />
        </LoadingRegion>
      </>
    );
  }

  if (doc?.status === "failed") {
    return (
      <>
        {header}
        <Card>
          <div role="alert" className="flex flex-col items-start gap-3">
            <p className="flex items-center gap-2 font-medium">
              <FileWarning size={20} className="text-danger" aria-hidden />
              {t("review.failedTitle")}
            </p>
            <p className="text-text-2">
              {doc.error_code
                ? t(`errors.${doc.error_code}`, { defaultValue: t("review.failedBody") })
                : t("review.failedBody")}
            </p>
            <div className="flex flex-wrap gap-3">
              <ButtonLink to="/upload">{t("review.tryAgain")}</ButtonLink>
              <ButtonLink to="/bills/new" variant="secondary">
                {t("review.enterManually")}
              </ButtonLink>
            </div>
          </div>
        </Card>
      </>
    );
  }

  if (processing && doc) {
    return (
      <>
        {header}
        <Card className="mx-auto max-w-xl">
          <ProcessingProgress stage={doc.stage} progress={doc.progress_pct} />
        </Card>
      </>
    );
  }

  return (
    <>
      {header}
      {extraction.isPending ? (
        <LoadingRegion label={t("app.loading")}>
          <SkeletonCard lines={6} kpi={false} />
        </LoadingRegion>
      ) : extraction.isError ? (
        <ErrorState
          title={t("errors.loadFailed")}
          message={errorMessage(t, extraction.error)}
          onRetry={() => void extraction.refetch()}
          retryLabel={t("common.retry")}
        />
      ) : doc ? (
        <ReviewPanel document={doc} extraction={extraction.data} />
      ) : null}
    </>
  );
}
