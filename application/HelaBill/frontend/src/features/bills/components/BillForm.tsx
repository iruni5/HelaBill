import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "react-i18next";
import type { BillWrite, Premises } from "@/api/types";
import { Button } from "@/design-system/Button";
import { InputField, SelectField } from "@/design-system/Field";
import { UsageFields } from "@/components/forms/UsageFields";
import { billFormSchema, toBillWrite } from "../billFormValues";
import type { BillFormValues } from "../billFormValues";

interface BillFormProps {
  initial: BillFormValues;
  premises: Premises[];
  submitLabel: string;
  pending: boolean;
  onSubmit: (body: BillWrite) => void;
}

/** Manual bill entry (units or readings + dates) using the same engine as uploads. */
export function BillForm({ initial, premises, submitLabel, pending, onSubmit }: BillFormProps) {
  const { t } = useTranslation();
  const form = useForm<BillFormValues>({
    resolver: zodResolver(billFormSchema),
    defaultValues: initial,
  });
  const errors = form.formState.errors;
  return (
    <form
      onSubmit={form.handleSubmit((v) => onSubmit(toBillWrite(v)))}
      noValidate
      className="flex flex-col gap-4"
    >
      {premises.length > 1 ? (
        <SelectField
          label={t("billForm.premises")}
          options={premises.map((p) => ({ value: p.id, label: p.nickname }))}
          {...form.register("premisesId")}
        />
      ) : null}
      <UsageFields
        register={form.register}
        watch={form.watch}
        setValue={form.setValue}
        errors={errors}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <InputField
          label={`${t("billForm.printedTotal")} (${t("common.optional")})`}
          inputMode="decimal"
          error={errors.printedTotal?.message ? t(errors.printedTotal.message) : undefined}
          {...form.register("printedTotal")}
        />
        <InputField
          label={`${t("billForm.dueDate")} (${t("common.optional")})`}
          type="date"
          {...form.register("dueDate")}
        />
      </div>
      <Button type="submit" loading={pending} className="self-start">
        {submitLabel}
      </Button>
    </form>
  );
}
