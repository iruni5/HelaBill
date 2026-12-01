import type { AnalyticsSummary } from "@/api/types";
import { decimalSign, formatPercent, roundDecimal } from "@/lib/format";

/** Statement-style insight: "Your usage rose **38%**, crossing the 60-unit band." (§8) */
export function insightParts(
  summary: AnalyticsSummary,
): { key: string; pct: string; suffixes: string[] } | null {
  const pct = summary.change_vs_previous?.units_pct;
  if (!pct) return null;
  const sign = decimalSign(roundDecimal(pct, 0));
  const key =
    sign > 0
      ? "dashboard.insight.rose"
      : sign < 0
        ? "dashboard.insight.fell"
        : "dashboard.insight.same";
  const codes = summary.flags.map((f) => f.code);
  const suffixes: string[] = [];
  if (sign > 0 && codes.includes("CROSSED_180_REGIME"))
    suffixes.push("dashboard.insight.crossed180");
  else if (sign > 0 && codes.includes("CROSSED_60_REGIME"))
    suffixes.push("dashboard.insight.crossed60");
  const magnitude = pct.startsWith("-") ? pct.slice(1) : pct;
  return { key, pct: formatPercent(magnitude), suffixes };
}
