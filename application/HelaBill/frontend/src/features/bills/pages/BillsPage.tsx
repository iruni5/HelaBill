import { useState } from "react";
import { useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { GitCompare, Plus, Upload } from "lucide-react";
import { Button, ButtonLink } from "@/design-system/Button";
import { Card } from "@/design-system/Card";
import { PillTabs } from "@/design-system/PillTabs";
import { LoadingRegion, Skeleton } from "@/design-system/Skeleton";
import { EmptyState, ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { useDocuments } from "@/features/upload/hooks";
import { BillRow } from "../components/BillRow";
import { UploadsList } from "../components/UploadsList";
import { useBills } from "../hooks";

type Tab = "bills" | "uploads";

function ListSkeleton() {
  return (
    <div className="flex flex-col gap-4 py-2">
      {[0, 1, 2].map((i) => (
        <Skeleton key={i} className="h-12 w-full" />
      ))}
    </div>
  );
}

export default function BillsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [tab, setTab] = useState<Tab>("bills");
  const [comparing, setComparing] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const bills = useBills();
  const documents = useDocuments();
  const items = bills.data?.pages.flatMap((p) => p.items) ?? [];

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((x) => x !== id) : [...current, id].slice(-2),
    );
  }

  function openCompare() {
    // Earlier bill first so deltas read "later minus earlier".
    const chosen = items
      .filter((b) => selected.includes(b.id))
      .sort((a, b) => a.period_start.localeCompare(b.period_start));
    if (chosen.length === 2) navigate(`/bills/compare?a=${chosen[0]?.id}&b=${chosen[1]?.id}`);
  }

  return (
    <>
      <PageHeader
        light={t("bills.titleLight")}
        bold={t("bills.titleBold")}
        actions={
          <>
            <ButtonLink to="/bills/new" variant="secondary" icon={<Plus size={18} aria-hidden />}>
              {t("bills.addManual")}
            </ButtonLink>
            {items.length >= 2 ? (
              <Button
                variant={comparing ? "primary" : "secondary"}
                icon={<GitCompare size={18} aria-hidden />}
                aria-pressed={comparing}
                onClick={() => {
                  setComparing((c) => !c);
                  setSelected([]);
                }}
              >
                {t("bills.compare")}
              </Button>
            ) : null}
          </>
        }
      />
      <div className="mb-4">
        <PillTabs
          label={t("bills.titleBold")}
          value={tab}
          onChange={setTab}
          tabs={[
            {
              value: "bills",
              label: t("bills.tabBills"),
              count: bills.data ? items.length : undefined,
            },
            { value: "uploads", label: t("bills.tabUploads"), count: documents.data?.items.length },
          ]}
        />
      </div>
      <Card role="tabpanel">
        {tab === "bills" ? (
          bills.isPending ? (
            <LoadingRegion label={t("app.loading")}>
              <ListSkeleton />
            </LoadingRegion>
          ) : bills.isError ? (
            <ErrorState
              title={t("errors.loadFailed")}
              message={errorMessage(t, bills.error)}
              onRetry={() => void bills.refetch()}
              retryLabel={t("common.retry")}
            />
          ) : items.length === 0 ? (
            <EmptyState
              message={t("bills.empty")}
              action={
                <ButtonLink to="/upload" icon={<Upload size={18} aria-hidden />}>
                  {t("dashboard.uploadCta")}
                </ButtonLink>
              }
            />
          ) : (
            <>
              {comparing ? (
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <p className="t-small text-text-2">{t("bills.compareSelect")}</p>
                  <Button disabled={selected.length !== 2} onClick={openCompare}>
                    {t("bills.compareSelected", { count: selected.length })}
                  </Button>
                </div>
              ) : null}
              <ul>
                {items.map((bill) => (
                  <BillRow
                    key={bill.id}
                    bill={bill}
                    selectable={comparing}
                    selected={selected.includes(bill.id)}
                    onToggle={toggle}
                  />
                ))}
              </ul>
              {bills.hasNextPage ? (
                <Button
                  variant="ghost"
                  block
                  loading={bills.isFetchingNextPage}
                  onClick={() => void bills.fetchNextPage()}
                >
                  {t("common.loadMore")}
                </Button>
              ) : null}
            </>
          )
        ) : documents.isPending ? (
          <ListSkeleton />
        ) : documents.isError ? (
          <ErrorState
            title={t("errors.loadFailed")}
            message={errorMessage(t, documents.error)}
            onRetry={() => void documents.refetch()}
            retryLabel={t("common.retry")}
          />
        ) : (
          <UploadsList items={documents.data.items} />
        )}
      </Card>
    </>
  );
}
