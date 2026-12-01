/**
 * Display formatters for money, units, percentages and dates.
 *
 * Money and units arrive from the API as decimal STRINGS ("4512.37"). They are formatted
 * with string and BigInt arithmetic only — never parseFloat — so a displayed rupee value can
 * never drift from the engine's Decimal result (CLAUDE.md rule 1). Numbers always use
 * Western digits in every language (§7 system prompt rule, §8).
 */

export type Lang = "en" | "si" | "ta";

const DECIMAL_RE = /^([+-])?(\d+)(?:\.(\d+))?$/;
const MINUS = "−"; // typographic minus sign
const EMPTY = "—";

export interface ParsedDecimal {
  negative: boolean;
  int: string;
  frac: string;
}

export function parseDecimal(value: string): ParsedDecimal | null {
  const match = DECIMAL_RE.exec(value.trim());
  if (!match) return null;
  const int = (match[2] ?? "0").replace(/^0+(?=\d)/, "");
  return { negative: match[1] === "-", int, frac: match[3] ?? "" };
}

/** Round a decimal string to `dp` places, half away from zero (same as Python ROUND_HALF_UP). */
export function roundDecimal(value: string, dp: number): string {
  const parsed = parseDecimal(value);
  if (!parsed) throw new Error(`Not a decimal string: ${value}`);
  const frac = parsed.frac.padEnd(dp + 1, "0");
  let scaled = BigInt(parsed.int + frac.slice(0, dp));
  if (Number(frac[dp]) >= 5) scaled += 1n;
  let digits = scaled.toString().padStart(dp + 1, "0");
  const isZero = /^0+$/.test(digits);
  const intPart = dp > 0 ? digits.slice(0, -dp) : digits;
  const fracPart = dp > 0 ? digits.slice(-dp) : "";
  digits = dp > 0 ? `${intPart}.${fracPart}` : intPart;
  return parsed.negative && !isZero ? `-${digits}` : digits;
}

/** -1, 0 or 1 for a decimal string. */
export function decimalSign(value: string): -1 | 0 | 1 {
  const parsed = parseDecimal(value);
  if (!parsed || /^0*$/.test(parsed.int + parsed.frac)) return 0;
  return parsed.negative ? -1 : 1;
}

function group(intDigits: string): string {
  return intDigits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function trimZeros(value: string): string {
  return value.includes(".") ? value.replace(/\.?0+$/, "") : value;
}

interface NumberOptions {
  /** Fixed decimal places (money) or maximum places (units) — see `trim`. */
  decimals: number;
  trim?: boolean;
  signed?: boolean;
}

/** Group thousands and round; returns e.g. "4,512.37", "+38", "−12.5". */
export function formatDecimal(
  value: string,
  { decimals, trim = false, signed = false }: NumberOptions,
): string {
  const rounded = roundDecimal(value, decimals);
  const negative = rounded.startsWith("-");
  const unsigned = negative ? rounded.slice(1) : rounded;
  const [intPart = "0", fracPart] = (trim ? trimZeros(unsigned) : unsigned).split(".");
  const body = fracPart ? `${group(intPart)}.${fracPart}` : group(intPart);
  if (negative) return `${MINUS}${body}`;
  if (signed && decimalSign(rounded) > 0) return `+${body}`;
  return body;
}

const CURRENCY: Record<Lang, string> = { en: "Rs", si: "රු.", ta: "ரூ." };

export function currencySymbol(lang: Lang = "en"): string {
  return CURRENCY[lang];
}

/** Money number only, always 2 decimals: "4,512.37". */
export function formatMoneyNumber(value: string | null | undefined, signed = false): string {
  if (value === null || value === undefined || !parseDecimal(value)) return EMPTY;
  return formatDecimal(value, { decimals: 2, signed });
}

/** Full money string: "Rs 4,512.37", "−Rs 312.00", "+Rs 50.00" (signed). */
export function formatLKR(
  value: string | null | undefined,
  { lang = "en", signed = false }: { lang?: Lang; signed?: boolean } = {},
): string {
  if (value === null || value === undefined || !parseDecimal(value)) return EMPTY;
  const body = formatDecimal(value, { decimals: 2, signed });
  const symbol = CURRENCY[lang];
  if (body.startsWith(MINUS)) return `${MINUS}${symbol} ${body.slice(1)}`;
  if (body.startsWith("+")) return `+${symbol} ${body.slice(1)}`;
  return `${symbol} ${body}`;
}

/** Units without trailing zeros: "145", "145.5", "1,200". */
export function formatUnitsNumber(value: string | null | undefined, signed = false): string {
  if (value === null || value === undefined || !parseDecimal(value)) return EMPTY;
  return formatDecimal(value, { decimals: 2, trim: true, signed });
}

export function formatKwh(value: string | null | undefined, signed = false): string {
  const number = formatUnitsNumber(value, signed);
  return number === EMPTY ? EMPTY : `${number} kWh`;
}

/** Percent with at most 1 decimal: "38%", "+38%", "−12.5%". */
export function formatPercent(value: string | null | undefined, signed = false): string {
  if (value === null || value === undefined || !parseDecimal(value)) return EMPTY;
  return `${formatDecimal(value, { decimals: 1, trim: true, signed })}%`;
}

const LOCALES: Record<Lang, string> = { en: "en-GB", si: "si-LK", ta: "ta-LK" };

function toUtcDate(iso: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!match) return null;
  return new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
}

/** "11 Nov 2026" (en). Dates are calendar dates, so formatting uses UTC to avoid TZ shifts. */
export function formatDate(
  iso: string | null | undefined,
  lang: Lang = "en",
  { withYear = true }: { withYear?: boolean } = {},
): string {
  if (!iso) return EMPTY;
  const date = toUtcDate(iso);
  if (!date) return EMPTY;
  return new Intl.DateTimeFormat(LOCALES[lang], {
    day: "numeric",
    month: "short",
    year: withYear ? "numeric" : undefined,
    timeZone: "UTC",
    numberingSystem: "latn",
  }).format(date);
}

/** "12 Oct – 11 Nov 2026". Bills run from one meter reading date to the next. */
export function formatPeriod(start: string, end: string, lang: Lang = "en"): string {
  const sameYear = start.slice(0, 4) === end.slice(0, 4);
  return `${formatDate(start, lang, { withYear: !sameYear })} – ${formatDate(end, lang)}`;
}

export function formatDateTime(iso: string | null | undefined, lang: Lang = "en"): string {
  if (!iso) return EMPTY;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return EMPTY;
  return new Intl.DateTimeFormat(LOCALES[lang], {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    numberingSystem: "latn",
  }).format(date);
}

/** Today as YYYY-MM-DD in local time. */
export function todayIso(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/** Add whole days to a YYYY-MM-DD date. */
export function addDaysIso(iso: string, days: number): string {
  const date = toUtcDate(iso);
  if (!date) return iso;
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** Whole days between two YYYY-MM-DD dates (end − start). */
export function daysBetween(start: string, end: string): number | null {
  const a = toUtcDate(start);
  const b = toUtcDate(end);
  if (!a || !b) return null;
  return Math.round((b.getTime() - a.getTime()) / 86_400_000);
}

/** Convert a fraction string to a percent string without floats: "0.025" → "2.5". */
export function fractionToPercent(value: string): string | null {
  const parsed = parseDecimal(value);
  if (!parsed) return null;
  const frac = parsed.frac.padEnd(2, "0");
  const int = (parsed.int + frac.slice(0, 2)).replace(/^0+(?=\d)/, "");
  const rest = frac.slice(2);
  const body = rest ? `${int}.${rest}` : int;
  return `${parsed.negative ? "-" : ""}${trimZeros(body)}`;
}
