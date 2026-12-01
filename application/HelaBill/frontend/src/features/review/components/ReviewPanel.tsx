import { useNavigate } from "react-router";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import type { DocumentStatus, Extraction, ExtractedField } from "@/api/types";
import { ProvenanceLabel } from "@/design-system/Badge";
import { Button } from "@/design-system/Button";
import { Card, CardHeader } from "@/design-system/Card";
import { ErrorState, Notice } from "@/design-system/States";
import { errorMessage, isApiError } from "@/api/errors";
import { ChecksList } from "./ChecksList";
import { FieldRow } from "./FieldRow";
import { FIELD_ORDER } from "./fieldInput";
import { useConfirmDocument, useFileUrl, usePatchExtraction } from "../hooks";

function sortFields(fields: ExtractedField[]): ExtractedField[] {
  const order = (name: string) => {
    const i = FIELD_ORDER.indexOf(name);
    return i === -1 ? FIELD_ORDER.length : i;
  };
  return [...fields].sort((a, b) => order(a.name) - order(b.name));
}

/** Flagged fields first, each with its crop; checks re-run on every save (§5 steps 11–12). */
export function ReviewPanel({
  document,
  extraction,
}: {
  document: DocumentStatus;
  extraction: Extraction;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const patch = usePatchExtraction(document.id);
  const confirm = useConfirmDocument(document.id);
  const isImage = document.mime_type.startsWith("image/");
  const fileUrl = useFileUrl(document.id, isImage);
  const imageUrl = isImage ? (fileUrl.data?.url ?? null) : null;

  const sorted = sortFields(extraction.fields);
  const flagged = sorted.filter((f) => f.status === "needs_review" || f.status === "missing");
  const settled = sorted.filter((f) => f.status === "ok" || f.status === "corrected");
  const save = (name: string, value: string | null) => patch.mutate({ [name]: value });
  const overlapBill =
    isApiError(confirm.error, "BILL_PERIOD_OVERLAP") &&
    typeof confirm.error.details.existing_bill_id === "string"
      ? confirm.error.details.existing_bill_id
      : null;

  const renderList = (fields: ExtractedField[]) => (
    <ul>
      {fields.map((field) => (
        <FieldRow
          key={`${field.name}-${field.status}-${field.user_value ?? field.value ?? ""}`}
          field={field}
          imageUrl={imageUrl}
          saving={patch.isPending && patch.variables !== undefined && field.name in patch.variables}
          onSave={save}
        />
      ))}
    </ul>
  );

  return (
    <div className="flex flex-col gap-4 lg:grid lg:grid-cols-12 lg:items-start">
      <div className="flex flex-col gap-4 lg:col-span-7">
        {flagged.length > 0 ? (
          <Card aria-labelledby="flagged-title">
            <CardHeader
              titleId="flagged-title"
              title={t("review.flaggedHeading")}
              sublabel={t(`review.route.${extraction.route}`)}
            />
            {renderList(flagged)}
          </Card>
        ) : null}
        <Card aria-labelledby="ok-title">
          <CardHeader
            titleId="ok-title"
            title={t("review.okHeading")}
            action={<ProvenanceLabel kind="bill">{t("provenance.bill")}</ProvenanceLabel>}
          />
          {renderList(settled)}
          {!isImage ? (
            <p className="t-caption mt-2 text-text-3">{t("review.previewUnavailable")}</p>
          ) : null}
        </Card>
        {patch.isError ? <ErrorState title={errorMessage(t, patch.error)} /> : null}
      </div>
      <div className="flex flex-col gap-4 lg:sticky lg:top-6 lg:col-span-5">
        <Card aria-labelledby="checks-title">
          <CardHeader titleId="checks-title" title={t("review.checksTitle")} />
          <ChecksList checks={extraction.checks} />
        </Card>
        <Card>
          {!extraction.can_confirm ? (
            <Notice tone="warn">
              {t("review.unresolved", { count: extraction.unresolved.length })}
            </Notice>
          ) : null}
          <Button
            block
            className="mt-3"
            disabled={!extraction.can_confirm}
            loading={confirm.isPending}
            onClick={() =>
              confirm.mutate(undefined, { onSuccess: (r) => navigate(`/bills/${r.bill_id}`) })
            }
          >
            {t("review.confirm")}
          </Button>
          {confirm.isError ? (
            <div className="mt-3">
              <ErrorState
                title={errorMessage(t, confirm.error)}
                message={
                  overlapBill ? (
                    <Link className="text-accent-text underline" to={`/bills/${overlapBill}`}>
                      {t("common.open")}
                    </Link>
                  ) : undefined
                }
              />
            </div>
          ) : null}
        </Card>
      </div>
    </div>
  );
}
