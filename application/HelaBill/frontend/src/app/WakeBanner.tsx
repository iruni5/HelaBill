import { useTranslation } from "react-i18next";
import { CloudOff, Moon } from "lucide-react";
import { Button } from "@/design-system/Button";
import { useDelayedFlag, useHealth } from "./health";

/**
 * Cold-start notice (§8 state patterns): if /health takes more than 3 s the free server is
 * probably asleep, so say so and keep retrying. Non-blocking: pages render underneath.
 */
export function WakeBanner() {
  const { t } = useTranslation();
  const health = useHealth();
  const slow = useDelayedFlag(health.isPending, 3000);

  if (health.isError) {
    return (
      <div
        role="alert"
        className="fixed inset-x-3 top-3 z-50 mx-auto max-w-lg rounded-control border border-danger/40 bg-panel-solid p-4"
      >
        <p className="flex items-center gap-2 font-medium">
          <CloudOff size={18} className="text-danger" aria-hidden />
          {t("wake.failedTitle")}
        </p>
        <p className="t-small mt-1 text-text-2">{t("wake.failedBody")}</p>
        <Button variant="secondary" className="mt-3" onClick={() => void health.refetch()}>
          {t("wake.retry")}
        </Button>
      </div>
    );
  }
  if (!slow) return null;
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed inset-x-3 top-3 z-50 mx-auto max-w-lg rounded-control border border-border bg-panel-solid p-4"
    >
      <p className="flex items-center gap-2 font-medium">
        <Moon size={18} className="text-text-2" aria-hidden />
        {t("wake.title")}
      </p>
      <p className="t-small mt-1 text-text-2">{t("wake.body")}</p>
      <div className="mt-3 h-1 overflow-hidden rounded-full bg-panel-strong" aria-hidden>
        <div className="h-full w-1/3 animate-pulse rounded-full bg-accent" />
      </div>
    </div>
  );
}
