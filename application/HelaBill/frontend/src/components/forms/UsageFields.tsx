import { useTranslation } from "react-i18next";
import type {
  FieldErrors,
  Path,
  PathValue,
  UseFormRegister,
  UseFormSetValue,
  UseFormWatch,
} from "react-hook-form";
import { InputField } from "@/design-system/Field";
import { PillTabs } from "@/design-system/PillTabs";
import type { UsageValues } from "./usageSchema";

interface UsageFieldsProps<T extends UsageValues> {
  register: UseFormRegister<T>;
  watch: UseFormWatch<T>;
  setValue: UseFormSetValue<T>;
  errors: FieldErrors<T>;
}

/** Dates + units-or-readings inputs, with number keypads on phones. */
export function UsageFields<T extends UsageValues>({
  register,
  watch,
  setValue,
  errors,
}: UsageFieldsProps<T>) {
  const { t } = useTranslation();
  const mode = watch("mode" as Path<T>) as UsageValues["mode"];
  const err = (name: keyof UsageValues) => {
    const message = (errors as FieldErrors<UsageValues>)[name]?.message;
    return typeof message === "string" ? t(message) : undefined;
  };
  const reg = (name: keyof UsageValues) => register(name as Path<T>);

  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <InputField
          label={t("billForm.periodStart")}
          type="date"
          error={err("periodStart")}
          {...reg("periodStart")}
        />
        <InputField
          label={t("billForm.periodEnd")}
          type="date"
          hint={t("billForm.periodHint")}
          error={err("periodEnd")}
          {...reg("periodEnd")}
        />
      </div>
      <div className="flex flex-col gap-2">
        <span className="t-small font-medium text-text-2" id="usage-mode-label">
          {t("billForm.inputMode")}
        </span>
        <PillTabs
          label={t("billForm.inputMode")}
          value={mode}
          onChange={(value) =>
            setValue("mode" as Path<T>, value as PathValue<T, Path<T>>, { shouldValidate: false })
          }
          tabs={[
            { value: "units", label: t("billForm.modeUnits") },
            { value: "readings", label: t("billForm.modeReadings") },
          ]}
        />
      </div>
      {mode === "units" ? (
        <InputField
          label={t("billForm.units")}
          inputMode="decimal"
          autoComplete="off"
          placeholder="145"
          error={err("units")}
          {...reg("units")}
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-3">
          <InputField
            label={t("billForm.prevReading")}
            inputMode="numeric"
            error={err("prevReading")}
            {...reg("prevReading")}
          />
          <InputField
            label={t("billForm.currReading")}
            inputMode="numeric"
            error={err("currReading")}
            {...reg("currReading")}
          />
          <InputField
            label={`${t("billForm.meterDigits")} (${t("common.optional")})`}
            inputMode="numeric"
            hint={t("billForm.meterDigitsHint")}
            error={err("meterDigits")}
            {...reg("meterDigits")}
          />
        </div>
      )}
    </div>
  );
}
