import { useConsumption, useSummary } from "@/features/analytics/hooks";

/** Everything the dashboard needs in one hook. */
export function useDashboard(premisesId?: string) {
  const summary = useSummary(premisesId);
  const consumption = useConsumption(premisesId);
  return { summary, consumption };
}
