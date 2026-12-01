import type { InputHTMLAttributes } from "react";

const DATE_FIELDS = new Set(["period_start", "period_end", "due_date"]);
const INTEGER_FIELDS = new Set(["billing_days", "prev_reading", "curr_reading"]);
const DECIMAL_FIELDS = new Set([
  "units_kwh",
  "energy_charge",
  "fixed_charge",
  "sscl",
  "arrears",
  "total_payable",
]);

/** Input attributes per field so phones show the right keyboard. */
export function inputPropsFor(name: string): InputHTMLAttributes<HTMLInputElement> {
  if (DATE_FIELDS.has(name)) return { type: "date" };
  if (INTEGER_FIELDS.has(name)) return { inputMode: "numeric", pattern: "[0-9]*" };
  if (DECIMAL_FIELDS.has(name)) return { inputMode: "decimal" };
  return { type: "text" };
}

export function isMoneyField(name: string): boolean {
  return ["energy_charge", "fixed_charge", "sscl", "arrears", "total_payable"].includes(name);
}

/** Display order on the review screen. */
export const FIELD_ORDER = [
  "period_start",
  "period_end",
  "prev_reading",
  "curr_reading",
  "units_kwh",
  "billing_days",
  "tariff_category",
  "energy_charge",
  "fixed_charge",
  "sscl",
  "arrears",
  "total_payable",
  "due_date",
  "account_number",
];
