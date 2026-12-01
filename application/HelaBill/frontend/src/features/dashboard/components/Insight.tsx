import { Trans } from "react-i18next";
import type { AnalyticsSummary } from "@/api/types";
import { insightParts } from "../insight";

export function Insight({ summary }: { summary: AnalyticsSummary }) {
  const parts = insightParts(summary);
  if (!parts) return null;
  return (
    <p className="text-[17px] leading-7 text-text-2">
      <Trans
        i18nKey={parts.key}
        values={{ pct: parts.pct }}
        components={{ strong: <strong translate="no" className="font-semibold text-text-1" /> }}
      />
      {parts.suffixes.map((key) => (
        <Trans key={key} i18nKey={key} />
      ))}
      <Trans i18nKey="dashboard.insight.end" />
    </p>
  );
}
