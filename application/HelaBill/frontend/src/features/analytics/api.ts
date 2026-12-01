import { api } from "@/api/client";
import type { AnalyticsSummary, ConsumptionPoint } from "@/api/types";

export const getSummary = (premisesId?: string) =>
  api<AnalyticsSummary>("/api/v1/analytics/summary", { query: { premises_id: premisesId } });

export const getConsumption = (params: { premisesId?: string; from?: string; to?: string } = {}) =>
  api<{ points: ConsumptionPoint[] }>("/api/v1/analytics/consumption", {
    query: { premises_id: params.premisesId, from: params.from, to: params.to },
  });
