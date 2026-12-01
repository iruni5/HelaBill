import type { TFunction } from "i18next";
import type { LineItem } from "@/api/types";
import { formatUnitsNumber, parseDecimal } from "@/lib/format";

/** Bill-style block name: "block.30_60" → "31–60 kWh", "block.180_plus" → "Above 180 kWh". */
export function blockLabel(t: TFunction, labelKey: string): string {
  const match = /^block\.([\d.]+)_([\d.]+|plus)$/.exec(labelKey);
  if (!match) return labelKey;
  const from = match[1] ?? "0";
  const to = match[2] ?? "plus";
  if (to === "plus") return t("breakdown.blockPlus", { from: formatUnitsNumber(from) });
  const parsed = parseDecimal(from);
  // Tariff tables print "31-60" for the half-open interval 30–60; mirror that for whole numbers.
  const shownFrom =
    from === "0" || !parsed || parsed.frac.replace(/0+$/, "") !== ""
      ? formatUnitsNumber(from)
      : String(BigInt(parsed.int) + 1n);
  return t("breakdown.block", { from: shownFrom, to: formatUnitsNumber(to) });
}

export function lineLabel(t: TFunction, item: LineItem): string {
  if (item.kind === "energy") return blockLabel(t, item.label_key);
  if (item.kind === "fixed") return t("breakdown.fixedCharge");
  return t("breakdown.levy", { id: item.label_key.replace(/^levy\./, "") });
}

/** Translate a warning code, including POLICY_UNVERIFIED.<policy>. */
export function warningText(t: TFunction, code: string): string {
  if (code.startsWith("POLICY_UNVERIFIED.")) {
    const policy = code.slice("POLICY_UNVERIFIED.".length);
    return t("warnings.POLICY_UNVERIFIED", {
      policy: t(`warnings.policies.${policy}`, { defaultValue: policy }),
    });
  }
  return t(`warnings.${code}`, { defaultValue: code });
}
