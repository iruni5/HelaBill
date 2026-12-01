import { api } from "@/api/client";
import type { DocumentListItem, Page, UploadAccepted } from "@/api/types";

export function uploadDocument(file: File, premisesId?: string): Promise<UploadAccepted> {
  const form = new FormData();
  form.append("file", file, file.name);
  if (premisesId) form.append("premises_id", premisesId);
  return api<UploadAccepted>("/api/v1/documents", { method: "POST", body: form });
}

export const listDocuments = (cursor?: string | null) =>
  api<Page<DocumentListItem>>("/api/v1/documents", { query: { limit: 20, cursor } });
