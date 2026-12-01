import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";
import type { BillWrite } from "@/api/types";
import { meKey } from "@/features/settings/hooks";
import { compareBills, createBill, deleteBill, getBill, listBills, updateBill } from "./api";

export const billKeys = {
  all: ["bills"] as const,
  list: (premisesId?: string) => ["bills", "list", premisesId ?? "all"] as const,
  detail: (id: string) => ["bills", "detail", id] as const,
  compare: (a: string, b: string) => ["bills", "compare", a, b] as const,
};

/** Bills, analytics and the profile (premises may be auto-created) change together. */
export function invalidateBillData(client: QueryClient) {
  void client.invalidateQueries({ queryKey: billKeys.all });
  void client.invalidateQueries({ queryKey: ["analytics"] });
  void client.invalidateQueries({ queryKey: meKey });
}

export function useBills(premisesId?: string) {
  return useInfiniteQuery({
    queryKey: billKeys.list(premisesId),
    queryFn: ({ pageParam }) => listBills({ premisesId, cursor: pageParam }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });
}

export function useBill(id: string | undefined) {
  return useQuery({
    queryKey: billKeys.detail(id ?? ""),
    queryFn: () => getBill(id ?? ""),
    enabled: Boolean(id),
  });
}

export function useCreateBill() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: BillWrite) => createBill(body),
    onSuccess: () => invalidateBillData(client),
  });
}

export function useUpdateBill(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<BillWrite>) => updateBill(id, body),
    onSuccess: () => invalidateBillData(client),
  });
}

export function useDeleteBill() {
  const client = useQueryClient();
  return useMutation({ mutationFn: deleteBill, onSuccess: () => invalidateBillData(client) });
}

export function useCompare(a: string | null, b: string | null) {
  return useQuery({
    queryKey: billKeys.compare(a ?? "", b ?? ""),
    queryFn: () => compareBills(a ?? "", b ?? ""),
    enabled: Boolean(a && b),
  });
}
