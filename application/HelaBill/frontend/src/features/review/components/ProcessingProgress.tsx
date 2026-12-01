import { useTranslation } from "react-i18next";
import { CheckCircle2, Circle, Loader2 } from "lucide-react";
import type { DocStage } from "@/api/types";
import { cn } from "@/design-system/cn";

const STAGES: DocStage[] = ["reading", "extracting", "checking"];

/** Stage progress: reading → extracting → checking (§8 processing screen). */
export function ProcessingProgress({ stage, progress }: { stage: DocStage; progress: number }) {
  const { t } = useTranslation();
  const currentIndex =
    stage === "queued" ? -1 : stage === "done" ? STAGES.length : STAGES.indexOf(stage);
  const pct = Math.max(4, Math.min(100, progress));
  return (
    <div className="flex flex-col gap-4">
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        aria-label={t(`review.stages.${stage}`)}
        className="h-1.5 overflow-hidden rounded-full bg-panel-strong"
      >
        <div
          className="transition-std h-full rounded-full bg-accent transition-[width]"
          style={{ width: `${pct}%` }}
        />
      </div>
      <ol className="flex flex-col gap-3" aria-live="polite">
        {stage === "queued" ? (
          <li className="flex items-center gap-2 text-text-2">
            <Loader2 size={18} className="animate-spin" aria-hidden />
            {t("review.stages.queued")}
          </li>
        ) : null}
        {STAGES.map((s, i) => {
          const done = i < currentIndex;
          const active = i === currentIndex;
          return (
            <li
              key={s}
              className={cn(
                "flex items-center gap-2",
                done || active ? "text-text-1" : "text-text-3",
              )}
            >
              {done ? (
                <CheckCircle2 size={18} className="text-ok" aria-hidden />
              ) : active ? (
                <Loader2 size={18} className="animate-spin text-accent" aria-hidden />
              ) : (
                <Circle size={18} aria-hidden />
              )}
              {t(`review.stages.${s}`)}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
