import { api } from "@/api/client";
import type {
  BillCompare,
  BillDetail,
  BillSummary,
  BillWithCalculation,
  BillWrite,
  Page,
} from "@/api/types";

export interface BillListParams {
  premisesId?: string;
  from?: string;
  to?: string;
  limit?: number;
  cursor?: string | null;
}

export const listBills = (p: BillListParams = {}) =>
  api<Page<BillSummary>>("/api/v1/bills", {
    query: {
      premises_id: p.premisesId,
      from: p.from,
      to: p.to,
      limit: p.limit ?? 20,
      cursor: p.cursor,
    },
  });

export const getBill = (id: string) => api<BillDetail>(`/api/v1/bills/${encodeURIComponent(id)}`);

export const createBill = (body: BillWrite) =>
  api<BillWithCalculation>("/api/v1/bills", { method: "POST", body });

export const updateBill = (id: string, body: Partial<BillWrite>) =>
  api<BillWithCalculation>(`/api/v1/bills/${encodeURIComponent(id)}`, { method: "PATCH", body });

export const deleteBill = (id: string) =>
  api<void>(`/api/v1/bills/${encodeURIComponent(id)}`, { method: "DELETE" });

export const compareBills = (a: string, b: string) =>
  api<BillCompare>("/api/v1/bills/compare", { query: { a, b } });
