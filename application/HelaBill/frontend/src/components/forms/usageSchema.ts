import { z } from "zod";
import { daysBetween } from "@/lib/format";

/**
 * Shared validation for "usage" inputs (calculator and manual bill entry). All values are kept
 * as strings from the inputs and sent to the API as decimal strings / integers — no floats.
 * Messages are i18n keys.
 */
export const UNITS_RE = /^\d{1,5}(\.\d{1,2})?$/;
export const READING_RE = /^\d{1,7}$/;
export const MONEY_RE = /^\d{1,9}(\.\d{1,2})?$/;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

export const usageFields = {
  mode: z.enum(["units", "readings"]),
  periodStart: z.string(),
  periodEnd: z.string(),
  units: z.string().trim(),
  prevReading: z.string().trim(),
  currReading: z.string().trim(),
  meterDigits: z.string().trim(),
};

export interface UsageValues {
  mode: "units" | "readings";
  periodStart: string;
  periodEnd: string;
  units: string;
  prevReading: string;
  currReading: string;
  meterDigits: string;
}

type Issue = (path: keyof UsageValues, message: string) => void;

/** Cross-field checks shared by both forms. */
export function checkUsage(values: UsageValues, issue: Issue): void {
  const required = "billForm.validation.required";
  if (!DATE_RE.test(values.periodStart)) issue("periodStart", required);
  if (!DATE_RE.test(values.periodEnd)) issue("periodEnd", required);
  const days = daysBetween(values.periodStart, values.periodEnd);
  if (days !== null && DATE_RE.test(values.periodStart) && DATE_RE.test(values.periodEnd)) {
    if (days < 1) issue("periodEnd", "billForm.validation.dateOrder");
    else if (days > 120) issue("periodEnd", "billForm.validation.maxDays");
  }
  if (values.mode === "units") {
    if (!values.units) issue("units", required);
    else if (!UNITS_RE.test(values.units)) issue("units", "billForm.validation.unitsInvalid");
    return;
  }
  const prevOk = READING_RE.test(values.prevReading);
  const currOk = READING_RE.test(values.currReading);
  if (!prevOk)
    issue("prevReading", values.prevReading ? "billForm.validation.readingInvalid" : required);
  if (!currOk)
    issue("currReading", values.currReading ? "billForm.validation.readingInvalid" : required);
  if (values.meterDigits && !/^\d$/.test(values.meterDigits)) {
    issue("meterDigits", "billForm.validation.readingInvalid");
  }
  if (
    prevOk &&
    currOk &&
    BigInt(values.currReading) < BigInt(values.prevReading) &&
    !values.meterDigits
  ) {
    issue("currReading", "billForm.validation.readingsOrder");
  }
}

/** API payload fragment for the usage part of a request. */
export function usagePayload(values: UsageValues) {
  const base = { period_start: values.periodStart, period_end: values.periodEnd };
  if (values.mode === "units") return { ...base, units_kwh: values.units };
  return {
    ...base,
    prev_reading: Number.parseInt(values.prevReading, 10),
    curr_reading: Number.parseInt(values.currReading, 10),
    ...(values.meterDigits ? { meter_digits: Number.parseInt(values.meterDigits, 10) } : {}),
  };
}
