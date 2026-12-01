import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "react-i18next";
import { Button } from "@/design-system/Button";
import { ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { CalculationResult } from "@/components/calculation/CalculationResult";
import { UsageFields } from "@/components/forms/UsageFields";
import { usagePayload } from "@/components/forms/usageSchema";
import type { UsageValues } from "@/components/forms/usageSchema";
import { useCalculate } from "../hooks";
import { calculatorSchema, defaultUsage } from "../schema";

/** Units or readings + dates → itemised estimate from the same engine as the upload path. */
export function CalculatorForm({ compact = false }: { compact?: boolean }) {
  const { t } = useTranslation();
  const mutation = useCalculate();
  const form = useForm<UsageValues>({
    resolver: zodResolver(calculatorSchema),
    defaultValues: defaultUsage(),
  });

  const onSubmit = form.handleSubmit((values) =>
    mutation.mutate({ category: "DOMESTIC", ...usagePayload(values) }),
  );

  return (
    <div className="flex flex-col gap-5">
      <form
        onSubmit={onSubmit}
        noValidate
        className="flex flex-col gap-4"
        aria-label={t("calculator.titleBold")}
      >
        <UsageFields
          register={form.register}
          watch={form.watch}
          setValue={form.setValue}
          errors={form.formState.errors}
        />
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" loading={mutation.isPending}>
            {t("calculator.submit")}
          </Button>
          {!compact ? (
            <span className="t-small text-text-3">{t("calculator.notStored")}</span>
          ) : null}
        </div>
      </form>
      {mutation.isError ? <ErrorState title={errorMessage(t, mutation.error)} /> : null}
      {mutation.data ? (
        <section aria-live="polite" aria-label={t("calculator.resultTitle")}>
          <h2 className="t-h2 mb-3">{t("calculator.resultTitle")}</h2>
          <CalculationResult calculation={mutation.data} />
        </section>
      ) : null}
    </div>
  );
}
