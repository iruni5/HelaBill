import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import type { Health } from "@/api/types";

export const healthKey = ["health"] as const;

export function fetchHealth(signal?: AbortSignal): Promise<Health> {
  return api<Health>("/api/v1/health", { auth: false, signal });
}

/** /health, retried while the free-tier API wakes up (~1 min cold start, §2/§12). */
export function useHealth() {
  return useQuery({
    queryKey: healthKey,
    queryFn: ({ signal }) => fetchHealth(signal),
    staleTime: 5 * 60_000,
    retry: 6,
    retryDelay: (attempt) => Math.min(2000 * 2 ** attempt, 15_000),
  });
}

/** True once `active` has stayed true for `ms` (used for the "waking up" threshold of 3 s). */
export function useDelayedFlag(active: boolean, ms: number): boolean {
  const [flag, setFlag] = useState(false);
  useEffect(() => {
    if (!active) {
      setFlag(false);
      return;
    }
    const timer = window.setTimeout(() => setFlag(true), ms);
    return () => window.clearTimeout(timer);
  }, [active, ms]);
  return flag;
}
