import { z } from "zod";
import { addDaysIso, todayIso } from "@/lib/format";
import { checkUsage, usageFields } from "@/components/forms/usageSchema";
import type { UsageValues } from "@/components/forms/usageSchema";

export const calculatorSchema = z
  .object(usageFields)
  .superRefine((values, ctx) =>
    checkUsage(values, (path, message) => ctx.addIssue({ code: "custom", path: [path], message })),
  );

export function defaultUsage(): UsageValues {
  const end = todayIso();
  return {
    mode: "units",
    periodStart: addDaysIso(end, -30),
    periodEnd: end,
    units: "",
    prevReading: "",
    currReading: "",
    meterDigits: "",
  };
}
