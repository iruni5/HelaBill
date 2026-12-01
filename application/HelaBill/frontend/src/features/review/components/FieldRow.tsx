import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Check, Pencil, X } from "lucide-react";
import type { ExtractedField } from "@/api/types";
import { FieldStatusChip } from "@/design-system/Badge";
import { Button } from "@/design-system/Button";
import { IconButton } from "@/design-system/IconButton";
import { cn } from "@/design-system/cn";
import { currentLang } from "@/i18n";
import { formatDate, formatLKR, fractionToPercent, roundDecimal } from "@/lib/format";
import { FieldCrop } from "./FieldCrop";
import { inputPropsFor, isMoneyField } from "./fieldInput";

interface FieldRowProps {
  field: ExtractedField;
  imageUrl: string | null;
  saving: boolean;
  onSave: (name: string, value: string | null) => void;
}

function displayValue(field: ExtractedField, value: string | null): string {
  if (value === null || value === "") return "—";
  if (["period_start", "period_end", "due_date"].includes(field.name))
    return formatDate(value, currentLang());
  if (isMoneyField(field.name)) return formatLKR(value, { lang: currentLang() });
  return value;
}

/** One extracted field: value, confidence chip, image crop, and accept / edit / clear. */
export function FieldRow({ field, imageUrl, saving, onSave }: FieldRowProps) {
  const { t } = useTranslation();
  const label = t(`review.fields.${field.name}`, { defaultValue: field.name });
  const current = field.user_value ?? field.value;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(current ?? "");
  const flagged = field.status === "needs_review" || field.status === "missing";
  const confidence = field.confidence ? fractionToPercent(field.confidence) : null;
  const inputId = `field-${field.name}`;

  return (
    <li
      className={cn(
        "flex flex-col gap-2 border-b border-border py-3 last:border-0",
        flagged && "rounded-control",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="t-small text-text-2" id={`${inputId}-label`}>
            {label}
          </p>
          {!editing ? (
            <p translate="no" className="tabular text-[17px] font-medium text-text-1">
              {displayValue(field, current)}
            </p>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <FieldStatusChip status={field.status}>
            {t(`review.status.${field.status}`)}
          </FieldStatusChip>
          {confidence && field.status !== "corrected" ? (
            <span translate="no" className="t-caption text-text-3">
              {t("review.confidence", { value: roundDecimal(confidence, 0) })}
            </span>
          ) : null}
        </div>
      </div>
      {field.bbox && imageUrl && !editing ? (
        <FieldCrop url={imageUrl} bbox={field.bbox} fieldLabel={label} />
      ) : null}
      {field.raw_text && field.raw_text !== current && !editing ? (
        <p translate="no" className="t-small text-text-3">
          {t("review.rawText", { text: field.raw_text })}
        </p>
      ) : null}
      {field.name === "account_number" ? (
        <p className="t-caption text-text-3">{t("review.maskedAccount")}</p>
      ) : null}
      {editing ? (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            onSave(field.name, draft.trim() === "" ? null : draft.trim());
            setEditing(false);
          }}
        >
          <input
            id={inputId}
            aria-labelledby={`${inputId}-label`}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            className="min-h-11 flex-1 rounded-control border border-border bg-panel-strong px-3 text-text-1"
            autoFocus
            {...inputPropsFor(field.name)}
          />
          <IconButton label={t("common.save")} type="submit" tone="accent">
            <Check size={18} aria-hidden />
          </IconButton>
          <IconButton label={t("common.cancel")} onClick={() => setEditing(false)}>
            <X size={18} aria-hidden />
          </IconButton>
        </form>
      ) : (
        <div className="flex flex-wrap gap-2">
          {field.status === "needs_review" && current ? (
            <Button
              variant="secondary"
              loading={saving}
              onClick={() => onSave(field.name, current)}
              icon={<Check size={16} aria-hidden />}
            >
              {t("common.accept")}
            </Button>
          ) : null}
          <Button
            variant="ghost"
            icon={<Pencil size={16} aria-hidden />}
            onClick={() => {
              setDraft(current ?? "");
              setEditing(true);
            }}
            aria-label={`${t("review.edit")}: ${label}`}
          >
            {t("review.edit")}
          </Button>
        </div>
      )}
    </li>
  );
}
