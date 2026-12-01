import { useQuery } from "@tanstack/react-query";
import { getConsumption, getSummary } from "./api";

export const analyticsKeys = {
  all: ["analytics"] as const,
  summary: (premisesId?: string) => ["analytics", "summary", premisesId ?? "all"] as const,
  consumption: (premisesId?: string) => ["analytics", "consumption", premisesId ?? "all"] as const,
};

export function useSummary(premisesId?: string) {
  return useQuery({
    queryKey: analyticsKeys.summary(premisesId),
    queryFn: () => getSummary(premisesId),
  });
}

export function useConsumption(premisesId?: string) {
  return useQuery({
    queryKey: analyticsKeys.consumption(premisesId),
    queryFn: () => getConsumption({ premisesId }),
  });
}
