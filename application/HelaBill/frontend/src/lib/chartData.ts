import type { ConsumptionPoint } from "@/api/types";
import { formatDate, parseDecimal, roundDecimal } from "./format";
import type { Lang } from "./format";

/**
 * Plotting needs numbers, so units/percent strings are converted HERE and only for chart
 * geometry. Money is never converted; every value shown to users comes from the strings.
 */
export function plotNumber(value: string | null | undefined): number {
  if (!value || !parseDecimal(value)) return 0;
  return Number(roundDecimal(value, 2));
}

export function shortPeriodLabel(point: Pick<ConsumptionPoint, "period_end">, lang: Lang): string {
  return formatDate(point.period_end, lang, { withYear: false });
}

/** Percent change of daily average vs the previous point, as a decimal string (1 dp). */
export function dailyChangePct(previous: string, current: string): string | null {
  const prev = parseDecimal(previous);
  const curr = parseDecimal(current);
  if (!prev || !curr) return null;
  // Scale both to 4 dp integers, then (curr − prev) / prev × 100 with BigInt, rounded half-up to 1 dp.
  const toScaled = (p: NonNullable<typeof prev>) =>
    BigInt((p.negative ? "-" : "") + p.int + p.frac.padEnd(4, "0").slice(0, 4));
  const a = toScaled(prev);
  const b = toScaled(curr);
  if (a === 0n) return null;
  const numerator = (b - a) * 10000n; // ×100 for percent, ×100 for 2 extra digits
  let q = numerator / a;
  const r = numerator % a;
  if (r !== 0n && 2n * (r < 0n ? -r : r) >= (a < 0n ? -a : a))
    q += numerator < 0n !== a < 0n ? -1n : 1n;
  const negative = q < 0n;
  const digits = (negative ? -q : q).toString().padStart(3, "0");
  const value = `${negative ? "-" : ""}${digits.slice(0, -2)}.${digits.slice(-2)}`;
  return roundDecimal(value, 1);
}
