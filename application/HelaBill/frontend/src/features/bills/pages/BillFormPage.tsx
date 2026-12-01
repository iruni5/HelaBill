import { Link, useNavigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import type { BillWrite } from "@/api/types";
import { Card } from "@/design-system/Card";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { ErrorState } from "@/design-system/States";
import { errorMessage, isApiError } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { useMe } from "@/features/settings/hooks";
import { BillForm } from "../components/BillForm";
import { valuesFromBill } from "../billFormValues";
import { useBill, useCreateBill, useUpdateBill } from "../hooks";

/** New manual bill (/bills/new) or edit an existing one (/bills/:id/edit). */
export default function BillFormPage() {
  const { t } = useTranslation();
  const { billId } = useParams();
  const navigate = useNavigate();
  const editing = Boolean(billId);
  const me = useMe();
  const existing = useBill(billId);
  const create = useCreateBill();
  const update = useUpdateBill(billId ?? "");
  const mutation = editing ? update : create;

  const loading = me.isPending || (editing && existing.isPending);
  const loadError = me.error ?? (editing ? existing.error : null);

  function submit(body: BillWrite) {
    mutation.mutate(body, {
      onSuccess: (result) => navigate(`/bills/${result.bill.id}`, { replace: true }),
    });
  }

  const overlapping = isApiError(mutation.error, "BILL_PERIOD_OVERLAP");
  const existingId =
    overlapping && isApiError(mutation.error) ? mutation.error.details.existing_bill_id : null;

  return (
    <div className="mx-auto w-full max-w-3xl">
      <PageHeader
        light={editing ? t("billForm.editLight") : t("billForm.newLight")}
        bold={editing ? t("billForm.editBold") : t("billForm.newBold")}
        sub={t("billForm.periodHint")}
        backTo={editing ? `/bills/${billId}` : "/bills"}
      />
      {loading ? (
        <LoadingRegion label={t("app.loading")}>
          <SkeletonCard lines={5} kpi={false} />
        </LoadingRegion>
      ) : loadError ? (
        <ErrorState title={t("errors.loadFailed")} message={errorMessage(t, loadError)} />
      ) : (
        <Card>
          <BillForm
            initial={valuesFromBill(existing.data?.bill, me.data?.premises ?? [])}
            premises={me.data?.premises ?? []}
            submitLabel={editing ? t("billForm.saveChanges") : t("billForm.submit")}
            pending={mutation.isPending}
            onSubmit={submit}
          />
          {mutation.isError ? (
            <div className="mt-4">
              <ErrorState
                title={errorMessage(t, mutation.error)}
                message={
                  typeof existingId === "string" ? (
                    <Link className="text-accent-text underline" to={`/bills/${existingId}`}>
                      {t("common.open")}
                    </Link>
                  ) : undefined
                }
              />
            </div>
          ) : null}
        </Card>
      )}
    </div>
  );
}
