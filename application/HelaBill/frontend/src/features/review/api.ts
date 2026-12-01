import { api, apiUrl } from "@/api/client";
import type { Calculation, DocumentStatus, Extraction, FileUrl } from "@/api/types";

const base = (id: string) => `/api/v1/documents/${encodeURIComponent(id)}`;

export const getDocument = (id: string) => api<DocumentStatus>(base(id));

export const getExtraction = (id: string) => api<Extraction>(`${base(id)}/extraction`);

export const patchExtraction = (id: string, fields: Record<string, string | null>) =>
  api<Extraction>(`${base(id)}/extraction`, { method: "PATCH", body: { fields } });

export const confirmDocument = (id: string, premisesId?: string) =>
  api<{ bill_id: string; calculation: Calculation }>(`${base(id)}/confirm`, {
    method: "POST",
    body: premisesId ? { premises_id: premisesId } : {},
  });

export const deleteDocument = (id: string, withBill = false) =>
  api<void>(base(id), { method: "DELETE", query: { with_bill: withBill } });

/** Short-lived signed URL; relative URLs are resolved against the API origin. */
export async function getFileUrl(id: string): Promise<FileUrl> {
  const result = await api<FileUrl>(`${base(id)}/file-url`);
  return { ...result, url: apiUrl(result.url) };
}
