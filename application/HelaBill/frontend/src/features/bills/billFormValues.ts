import { z } from "zod";
import type { Bill, BillWrite, Premises } from "@/api/types";
import { MONEY_RE, checkUsage, usageFields, usagePayload } from "@/components/forms/usageSchema";
import type { UsageValues } from "@/components/forms/usageSchema";
import { defaultUsage } from "@/features/calculator/schema";

export interface BillFormValues extends UsageValues {
  printedTotal: string;
  dueDate: string;
  premisesId: string;
}

export const billFormSchema = z
  .object({
    ...usageFields,
    printedTotal: z.string().trim(),
    dueDate: z.string(),
    premisesId: z.string(),
  })
  .superRefine((values, ctx) => {
    checkUsage(values, (path, message) => ctx.addIssue({ code: "custom", path: [path], message }));
    if (values.printedTotal && !MONEY_RE.test(values.printedTotal.replace(/,/g, ""))) {
      ctx.addIssue({
        code: "custom",
        path: ["printedTotal"],
        message: "billForm.validation.moneyInvalid",
      });
    }
  });

export function valuesFromBill(bill: Bill | undefined, premises: Premises[]): BillFormValues {
  const base = defaultUsage();
  if (!bill) return { ...base, printedTotal: "", dueDate: "", premisesId: premises[0]?.id ?? "" };
  const hasReadings = bill.prev_reading !== null && bill.curr_reading !== null;
  return {
    mode: hasReadings ? "readings" : "units",
    periodStart: bill.period_start,
    periodEnd: bill.period_end,
    units: bill.units_kwh,
    prevReading: hasReadings ? String(bill.prev_reading) : "",
    currReading: hasReadings ? String(bill.curr_reading) : "",
    meterDigits: "",
    printedTotal: bill.printed_total ?? "",
    dueDate: bill.due_date ?? "",
    premisesId: bill.premises_id,
  };
}

export function toBillWrite(values: BillFormValues): BillWrite {
  return {
    ...usagePayload(values),
    premises_id: values.premisesId || undefined,
    printed_total: values.printedTotal ? values.printedTotal.replace(/,/g, "") : undefined,
    due_date: values.dueDate || undefined,
    tariff_category: "DOMESTIC",
  };
}
