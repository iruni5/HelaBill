import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DocStatus } from "@/api/types";
import { invalidateBillData } from "@/features/bills/hooks";
import { documentKeys } from "@/features/upload/hooks";
import { confirmDocument, getDocument, getExtraction, getFileUrl, patchExtraction } from "./api";

const SETTLED: DocStatus[] = ["needs_review", "confirmed", "failed"];

export function isSettled(status: DocStatus | undefined): boolean {
  return status !== undefined && SETTLED.includes(status);
}

/** Poll interval: 2 s, backing off ×1.5 every 5 polls, capped at 10 s (§2 flow 5). */
export function pollInterval(updates: number): number {
  return Math.min(Math.round(2000 * 1.5 ** Math.floor(updates / 5)), 10_000);
}

export function useDocumentStatus(id: string | undefined) {
  return useQuery({
    queryKey: documentKeys.detail(id ?? ""),
    queryFn: () => getDocument(id ?? ""),
    enabled: Boolean(id),
    refetchInterval: (query) =>
      isSettled(query.state.data?.status) ? false : pollInterval(query.state.dataUpdateCount),
  });
}

export function useExtraction(id: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: documentKeys.extraction(id ?? ""),
    queryFn: () => getExtraction(id ?? ""),
    enabled: Boolean(id) && enabled,
  });
}

export function usePatchExtraction(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (fields: Record<string, string | null>) => patchExtraction(id, fields),
    onSuccess: (extraction) => client.setQueryData(documentKeys.extraction(id), extraction),
  });
}

export function useConfirmDocument(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (premisesId?: string) => confirmDocument(id, premisesId),
    onSuccess: () => {
      invalidateBillData(client);
      void client.invalidateQueries({ queryKey: documentKeys.all });
    },
  });
}

/** Signed URL for image previews; refreshed before its few-minute expiry. */
export function useFileUrl(id: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ["documents", "file-url", id ?? ""],
    queryFn: () => getFileUrl(id ?? ""),
    enabled: Boolean(id) && enabled,
    staleTime: 3 * 60_000,
    refetchInterval: 4 * 60_000,
    retry: false,
  });
}
