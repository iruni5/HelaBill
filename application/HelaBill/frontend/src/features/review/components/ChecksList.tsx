import { useTranslation } from "react-i18next";
import { CheckCircle2, XCircle } from "lucide-react";
import type { ValidationCheck } from "@/api/types";

/** Cross-checks (§5 validation rules) with pass/fail in words and icons. */
export function ChecksList({ checks }: { checks: ValidationCheck[] }) {
  const { t } = useTranslation();
  if (checks.length === 0) return null;
  return (
    <ul className="flex flex-col gap-2">
      {checks.map((check) => (
        <li key={check.rule} className="t-small flex gap-2">
          {check.passed ? (
            <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-ok" aria-hidden />
          ) : (
            <XCircle size={16} className="mt-0.5 shrink-0 text-danger" aria-hidden />
          )}
          <span className="text-text-1">
            <span className="sr-only">
              {check.passed ? t("review.checkPassed") : t("review.checkFailed")}:{" "}
            </span>
            {t(`review.rules.${check.rule}`, { defaultValue: check.message })}
            {!check.passed && check.message ? (
              <span className="block text-text-2">{check.message}</span>
            ) : null}
          </span>
        </li>
      ))}
    </ul>
  );
}
