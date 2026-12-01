import { useTranslation } from "react-i18next";
import { CheckCircle2, Scale } from "lucide-react";
import { Badge } from "@/design-system/Badge";
import { currentLang } from "@/i18n";
import { decimalSign, formatLKR } from "@/lib/format";

/** Printed − calculated. Zero means the bill matches HelaBill's calculation. */
export function DifferenceBadge({ difference }: { difference: string | null }) {
  const { t } = useTranslation();
  if (difference === null) return null;
  if (decimalSign(difference) === 0) {
    return (
      <Badge tone="ok" icon={<CheckCircle2 size={12} aria-hidden />}>
        {t("bills.matches")}
      </Badge>
    );
  }
  return (
    <Badge tone="warn" icon={<Scale size={12} aria-hidden />}>
      <span translate="no">{formatLKR(difference, { lang: currentLang(), signed: true })}</span>
    </Badge>
  );
}
